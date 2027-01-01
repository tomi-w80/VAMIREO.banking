"""Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (Passkeys nach WebAuthn, B-X-08).

Ein Passkey ersetzt Passwort und Einmalcode: Der Schlüssel liegt auf dem Gerät (Besitz) und wird nur nach Prüfung
der Person durch das Gerät benutzt (Fingerabdruck, Gesicht oder Gerätesperre). Diese Prüfung ist hier Pflicht, sonst
wäre es nur ein Faktor (B-X-02). Biometrische Daten verlassen das Gerät nie; gespeichert wird ein öffentlicher
Schlüssel, der für sich nichts öffnet.

Verwaltungsrechte gibt es über einen Passkey nicht (TA-P02, TA-P03): Wer sie hat, kann keinen einrichten oder
benutzen, und eine laufende Sitzung erhält sie auch dann nicht, wenn die Rolle später dazukommt (authz/principal.py).
"""

import hmac
import json
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit

import webauthn
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.authn.directory import DirectoryError, DirectoryUnavailable
from app.authz.permissions import admin_permissions
from app.authz.principal import Principal, load_principal
from app.core.crypto import derive_key
from app.core.errors import AppError, bad_request, not_found
from app.core.time import utcnow
from app.models import Passkey, User, UserSession
from app.services import audit, notifications
from app.services.auth import LoginResult, fail, rate_limited, success
from app.services.kerberos import register_token
from app.services.ldap_config import directory
from app.services.ldap_sessions import sync_profile
from app.services.settings import get_system_settings
from app.version import PRODUCT_NAME

log = logging.getLogger("app.passkeys")

MAX_PER_USER = 10
# Kürzer als das Gedächtnis von register_token: Eine verbrauchte Aufgabe ist abgelaufen, bevor sie vergessen wird.
CHALLENGE_TTL = timedelta(minutes=5)
_TIMEOUT_MS = 120_000
FAILURE = (
    "Die Anmeldung mit Fingerabdruck war nicht möglich. Bitte melden Sie sich mit Benutzername, Passwort und Code an."
)
NOT_FOR_ADMINS = (
    "Personen mit Verwaltungsrechten melden sich immer mit Passwort und Code an. Nutzen Sie für die Verwaltung ein "
    "eigenes Benutzerkonto."
)


@dataclass(frozen=True)
class Site:
    """Adresse, an die Passkeys gebunden sind. Sie stammt aus der Einstellung, nie aus dem Kopf der Anfrage."""

    host: str
    origin: str


def site(db: Session) -> Site | None:
    """``None``, solange keine geeignete Adresse eingetragen ist: Browser verlangen HTTPS und einen Namen."""
    parts = urlsplit(get_system_settings(db).app_base_url)
    host = (parts.hostname or "").lower()
    if not host or (parts.scheme != "https" and host != "localhost"):
        return None
    try:
        ip_address(host)
    except ValueError:
        pass
    else:
        return None
    default_port = {"https": 443, "http": 80}[parts.scheme]
    port = f":{parts.port}" if parts.port and parts.port != default_port else ""
    return Site(host, f"{parts.scheme}://{host}{port}")


def _require_site(db: Session) -> Site:
    current = site(db)
    if current is None:
        raise AppError(
            404,
            "passkeys_unavailable",
            "Die Anmeldung mit Fingerabdruck ist nicht eingerichtet: Es fehlt die öffentliche HTTPS-Adresse der "
            "Anwendung (sys → Einstellungen).",
        )
    return current


# ------------------------------------------------------------------- Aufgaben (Challenges)
# Die Aufgabe trägt Ablauf und Zweck samt Prüfwert in sich. So legt ein Aufruf ohne Anmeldung nichts in der
# Datenbank ab; erst eine eingelöste Aufgabe wird vermerkt und gilt danach nicht mehr.


def _seal(body: bytes, purpose: str) -> bytes:
    return hmac.new(derive_key("passkey-challenge"), purpose.encode() + b"\0" + body, sha256).digest()


def _new_challenge(purpose: str) -> bytes:
    body = secrets.token_bytes(24) + int(utcnow().timestamp()).to_bytes(8, "big")
    return body + _seal(body, purpose)


def _redeem(db: Session, credential: dict[str, Any], purpose: str) -> bytes | None:
    """Aufgabe aus der Antwort des Geräts, falls sie von hier stammt, noch gilt und nicht verbraucht ist."""
    try:
        client_data = json.loads(base64url_to_bytes(credential["response"]["clientDataJSON"]))
        challenge = base64url_to_bytes(client_data["challenge"])
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        return None
    body, seal = challenge[:32], challenge[32:]
    if len(challenge) != 64 or not hmac.compare_digest(seal, _seal(body, purpose)):
        return None
    if utcnow().timestamp() - int.from_bytes(body[24:], "big") > CHALLENGE_TTL.total_seconds():
        return None
    return challenge if register_token(db, challenge) else None


# ------------------------------------------------------------------- Einrichten und entfernen


def list_own(db: Session, user_id: uuid.UUID) -> list[Passkey]:
    return list(
        db.execute(select(Passkey).where(Passkey.user_id == user_id).order_by(Passkey.created_at, Passkey.id)).scalars()
    )


def is_admin(db: Session, user: User) -> bool:
    """Nach den Rollen der Person, nicht nach der Sitzung: Einer Passkey-Sitzung fehlen diese Rechte ohnehin."""
    return bool(admin_permissions(load_principal(db, user).permissions))


def _purpose(sess: UserSession) -> str:
    return f"register:{sess.id}"


def registration_options(db: Session, principal: Principal) -> dict[str, Any]:
    """Aufgabe zum Einrichten. Der Aufrufer hat den Einmalcode geprüft; die Aufgabe gilt nur für diese Sitzung."""
    current = _require_site(db)
    if is_admin(db, principal.user):
        raise bad_request(NOT_FOR_ADMINS)
    user = principal.user
    existing = list_own(db, user.id)
    if len(existing) >= MAX_PER_USER:
        raise bad_request(f"Es sind höchstens {MAX_PER_USER} Geräte möglich. Entfernen Sie zuerst ein nicht genutztes.")
    options = webauthn.generate_registration_options(
        rp_id=current.host,
        rp_name=PRODUCT_NAME,
        user_id=user.id.bytes,
        user_name=user.username,
        user_display_name=user.display_name,
        challenge=_new_challenge(_purpose(principal.active_session)),
        timeout=_TIMEOUT_MS,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED, user_verification=UserVerificationRequirement.REQUIRED
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=p.credential_id) for p in existing if p.host == current.host
        ],
    )
    result: dict[str, Any] = json.loads(webauthn.options_to_json(options))
    return result


def register(db: Session, principal: Principal, name: str, credential: dict[str, Any]) -> Passkey:
    current = _require_site(db)
    if is_admin(db, principal.user):
        raise bad_request(NOT_FOR_ADMINS)
    challenge = _redeem(db, credential, _purpose(principal.active_session))
    if challenge is None:
        db.commit()
        raise bad_request("Die Einrichtung ist abgelaufen. Bitte beginnen Sie noch einmal.")
    try:
        verified = webauthn.verify_registration_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=current.host,
            expected_origin=current.origin,
            require_user_verification=True,
        )
    except Exception as exc:  # noqa: BLE001 – fremde, beliebig geformte Eingabe: jede Abweichung ist eine Ablehnung
        log.info("Passkey abgelehnt: %s", type(exc).__name__)
        db.commit()
        raise bad_request("Das Gerät konnte nicht eingerichtet werden. Bitte versuchen Sie es noch einmal.") from exc
    # Gleichzeitige Einrichtungen derselben Person nacheinander, sonst ließe sich die Obergrenze überschreiten
    db.execute(select(User.id).where(User.id == principal.user.id).with_for_update())
    count = db.execute(
        select(func.count()).select_from(Passkey).where(Passkey.user_id == principal.user.id)
    ).scalar_one()
    known = db.execute(select(Passkey.id).where(Passkey.credential_id == verified.credential_id)).first()
    if known or count >= MAX_PER_USER:
        db.commit()
        raise bad_request("Dieses Gerät ist schon eingerichtet." if known else "Es sind zu viele Geräte eingerichtet.")
    passkey = Passkey(
        user_id=principal.user.id,
        credential_id=verified.credential_id,
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        host=current.host,
        name=name,
        synced=verified.credential_backed_up,
    )
    db.add(passkey)
    db.flush()
    audit.record(
        db,
        "user.passkey.added",
        principal.actor,
        object_type="user",
        object_id=principal.user.id,
        details={"passkey_id": str(passkey.id), "synced": passkey.synced},
    )
    # Hätte jemand anderes das Gerät eingerichtet, soll es die Person bemerken
    notifications.notify(
        db,
        [principal.user.id],
        type="access",
        text="Ein neues Gerät kann sich mit Fingerabdruck als Sie anmelden. Waren Sie das nicht, entfernen Sie es in "
        "den Benutzereinstellungen.",
        dedup_key=f"passkey:{passkey.id}",
        link="/konto",
    )
    db.commit()
    return passkey


def remove(db: Session, principal: Principal, passkey_id: uuid.UUID) -> None:
    """Gerät entfernen und seine Sitzungen beenden, außer der eigenen: Ein verlorenes Handy ist sofort draußen."""
    # Gesperrt, damit keine gerade laufende Anmeldung mit diesem Gerät eine Sitzung übrig lässt
    passkey = db.get(Passkey, passkey_id, with_for_update=True)
    if passkey is None or passkey.user_id != principal.user.id:
        raise not_found("Gerät nicht gefunden.")
    db.execute(
        update(UserSession)
        .where(
            UserSession.passkey_id == passkey.id,
            UserSession.id != principal.active_session.id,
            UserSession.state.in_(("active", "suspended")),
        )
        .values(state="revoked", revoke_reason="passkey_removed")
    )
    db.delete(passkey)
    audit.record(
        db,
        "user.passkey.removed",
        principal.actor,
        object_type="user",
        object_id=principal.user.id,
        details={"passkey_id": str(passkey_id)},
    )
    db.commit()


# ------------------------------------------------------------------- Anmelden


def login_options(db: Session) -> dict[str, Any]:
    """Ohne Benutzernamen und ohne Liste bekannter Schlüssel: Die Antwort verrät nicht, wer einen Passkey hat."""
    current = _require_site(db)
    options = webauthn.generate_authentication_options(
        rp_id=current.host,
        challenge=_new_challenge("login"),
        timeout=_TIMEOUT_MS,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    result: dict[str, Any] = json.loads(webauthn.options_to_json(options))
    return result


def login(db: Session, credential: dict[str, Any], ip: str | None, user_agent: str | None) -> LoginResult:
    current = _require_site(db)

    def reject(reason: str, user: User | None = None, status: int = 401, message: str = FAILURE) -> AppError:
        username = user.username if user else ""
        return fail(db, "passkey", username, ip, reason, user, status=status, message=message)

    limited = rate_limited(db, "passkey", "", ip)
    if limited:
        raise reject(
            limited,
            status=429,
            message="Zu viele fehlgeschlagene Anmeldeversuche. Bitte versuchen Sie es später erneut.",
        )
    challenge = _redeem(db, credential, "login")
    if challenge is None:
        raise reject("invalid_challenge")
    try:
        credential_id = base64url_to_bytes(credential["rawId"])
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise reject("malformed") from exc
    # Gesperrt bis zum Abschluss: Zwei gleichzeitige Anmeldungen dürfen den Zähler nicht gegenseitig überholen
    passkey = db.execute(
        select(Passkey).where(Passkey.credential_id == credential_id).with_for_update()
    ).scalar_one_or_none()
    if passkey is None:
        raise reject(
            "unknown_passkey",
            message="Dieses Gerät ist hier nicht mehr eingerichtet. Melden Sie sich mit Benutzername, Passwort und "
            "Code an und richten Sie es in den Benutzereinstellungen neu ein.",
        )
    user = db.get_one(User, passkey.user_id)
    try:
        verified = webauthn.verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=current.host,
            expected_origin=current.origin,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except Exception as exc:  # noqa: BLE001 – fremde, beliebig geformte Eingabe: jede Abweichung ist eine Ablehnung
        log.info("Passkey-Anmeldung abgelehnt: %s", type(exc).__name__)
        raise reject("invalid_assertion", user) from exc

    # Ab hier ist die Person bewiesen; jetzt dieselben Bedingungen wie bei jeder anderen Anmeldung
    if user.account_type == "ldap":
        _check_directory(db, user, reject)
    if not user.is_active:
        raise reject("user_deactivated", user)
    if not user.mfa_enabled:
        raise reject("mfa_not_set_up", user)
    if is_admin(db, user):
        raise reject("admin_needs_code", user, status=403, message=NOT_FOR_ADMINS)
    passkey.sign_count = verified.new_sign_count
    passkey.synced = verified.credential_backed_up
    passkey.last_used_at = utcnow()
    return success(db, user, user.account_type, ip, user_agent, method="passkey", passkey_id=passkey.id)


def _check_directory(db: Session, user: User, reject: Any) -> None:
    """Der Verzeichnisdienst bleibt maßgeblich: gesperrt, gelöscht oder nicht in der Gruppe heißt keine Anmeldung."""
    try:
        result = directory(db).revalidate(user.directory_id or "")
    except DirectoryUnavailable as exc:
        log.warning("Verzeichnisdienst nicht verfügbar: %s", exc.code)
        raise reject(
            exc.code,
            user,
            status=503,
            message="Der Verzeichnisdienst ist derzeit nicht erreichbar. Eine Anmeldung mit Domänenkonto ist "
            "momentan nicht möglich.",
        ) from exc
    except DirectoryError as exc:
        raise reject(exc.code, user) from exc
    if result.status != "ok":
        raise reject(result.status, user)
    if result.user:
        sync_profile(db, user, result.user)
