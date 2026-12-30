"""Anmeldung mit lokalem Konto oder Domänenkonto (AUTH-01). Kein automatischer Rückfall zwischen den Kontotypen."""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authn import kerberos, mfa, passwords, sessions
from app.authn.directory import AuthRejected, DirectoryError, DirectoryUnavailable, DirectoryUser
from app.core.config import get_settings
from app.core.crypto import hmac_hex
from app.core.errors import AppError
from app.core.time import utcnow
from app.models import LoginAttempt, User, UserSession
from app.services import audit
from app.services.kerberos import get_kerberos_settings, register_token
from app.services.ldap_config import directory, get_config
from app.services.ldap_sessions import sync_profile
from app.services.settings import get_system_settings

log = logging.getLogger("app.auth")

GENERIC_FAILURE = "Anmeldung fehlgeschlagen. Bitte prüfen Sie Benutzername, Passwort und Kontotyp."
_WINDOW = timedelta(minutes=15)


@dataclass
class LoginResult:
    token: str
    session: UserSession
    user: User


def fail(
    db: Session,
    account_type: str,
    username: str,
    ip: str | None,
    reason: str,
    user: User | None = None,
    status: int = 401,
    message: str = GENERIC_FAILURE,
) -> AppError:
    db.add(
        LoginAttempt(
            username_hash=hmac_hex("login-username", username.lower()),
            ip_hash=hmac_hex("login-ip", ip) if ip else None,
            account_type=account_type,
            success=False,
            reason_code=reason,
        )
    )
    audit.record(
        db,
        "auth.login.failed",
        audit.Actor(user.id if user else None, ip),
        object_type="user",
        object_id=user.id if user else None,
        details={"account_type": account_type, "reason": reason},
    )
    db.commit()
    return AppError(status, "login_failed" if status == 401 else reason, message)


def rate_limited(db: Session, account_type: str, username: str, ip: str | None) -> str | None:
    settings = get_system_settings(db)
    since = utcnow() - _WINDOW
    if ip:
        ip_failures = db.execute(
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                LoginAttempt.ip_hash == hmac_hex("login-ip", ip),
                LoginAttempt.success.is_(False),
                LoginAttempt.created_at >= since,
            )
        ).scalar_one()
        if ip_failures >= settings.login_rate_limit_per_ip:
            return "rate_limited_ip"
    if account_type == "ldap":
        user_failures = db.execute(
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                LoginAttempt.username_hash == hmac_hex("login-username", username.lower()),
                LoginAttempt.success.is_(False),
                LoginAttempt.created_at >= since,
            )
        ).scalar_one()
        if user_failures >= settings.local_lockout_threshold:
            return "rate_limited_user"
    return None


def _mfa_flags(user: User) -> tuple[bool, bool]:
    """(Code nötig, Einrichtung nötig): Zwei-Faktor gilt für jede Person und jede Anmeldeart (B-X-02, TA-P03).

    „Gerät merken“ gibt es bewusst nicht. Ohne Code geht es nur mit einem Passkey, der selbst zwei Faktoren prüft.
    """
    return (True, False) if user.mfa_enabled else (False, True)


def success(
    db: Session,
    user: User,
    account_type: str,
    ip: str | None,
    user_agent: str | None,
    method: str | None = None,
    passkey_id: uuid.UUID | None = None,
) -> LoginResult:
    # Ein Passkey hat beide Faktoren schon geprüft (services/passkeys.py)
    mfa_required, mfa_setup_required = (False, False) if passkey_id else _mfa_flags(user)
    token, sess = sessions.create(
        db,
        user,
        account_type,
        mfa_required=mfa_required,
        mfa_setup_required=mfa_setup_required,
        user_agent=user_agent,
        passkey_id=passkey_id,
    )
    user.last_login_at = utcnow()
    db.add(
        LoginAttempt(
            username_hash=hmac_hex("login-username", user.username.lower()),
            ip_hash=hmac_hex("login-ip", ip) if ip else None,
            account_type=account_type,
            success=True,
        )
    )
    audit.record(
        db,
        "auth.login.success",
        audit.Actor(user.id, ip),
        object_type="session",
        object_id=sess.id,
        details={
            "account_type": account_type,
            "method": method or account_type,
            "mfa_required": mfa_required,
            "mfa_setup_required": mfa_setup_required,
        },
    )
    db.commit()
    return LoginResult(token, sess, user)


def login(
    db: Session, account_type: str, username: str, password: str, ip: str | None, user_agent: str | None
) -> LoginResult:
    username = username.strip()
    limited = rate_limited(db, account_type, username, ip)
    if limited:
        raise fail(
            db,
            account_type,
            username,
            ip,
            limited,
            status=429,
            message="Zu viele fehlgeschlagene Anmeldeversuche. Bitte versuchen Sie es später erneut.",
        )
    if account_type == "auto":
        # Ein Formular für alle Kontoarten (TA-A02): Ein vorhandenes lokales Konto wird nur lokal geprüft,
        # alles andere gegen das Verzeichnis, sofern es eingeschaltet ist.
        known = db.execute(select(User.account_type).where(User.username == username)).scalar_one_or_none()
        use_directory = known != "local" and get_config(db).enabled
        account_type = "ldap" if use_directory else "local"
    if account_type == "local":
        return _login_local(db, username, password, ip, user_agent)
    return _login_ldap(db, username, password, ip, user_agent)


def _login_local(db: Session, username: str, password: str, ip: str | None, user_agent: str | None) -> LoginResult:
    settings = get_system_settings(db)
    user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if user is None or user.account_type != "local":
        passwords.verify_password(None, password)  # gleiche Laufzeit wie bei existierendem Konto
        reason = "unknown_user" if user is None else "wrong_account_type"
        raise fail(db, "local", username, ip, reason, user)
    now = utcnow()
    if user.locked_until and user.locked_until > now:
        raise fail(
            db,
            "local",
            username,
            ip,
            "account_locked",
            user,
            status=429,
            message="Das Konto ist wegen zu vieler Fehlversuche vorübergehend gesperrt.",
        )
    if not passwords.verify_password(user.password_hash, password):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.local_lockout_threshold:
            user.locked_until = now + timedelta(minutes=settings.local_lockout_minutes)
            user.failed_login_count = 0
            audit.record(db, "auth.account.locked", audit.Actor(None, ip), object_type="user", object_id=user.id)
        raise fail(db, "local", username, ip, "invalid_credentials", user)
    if not user.is_active:
        raise fail(db, "local", username, ip, "user_deactivated", user)
    user.failed_login_count = 0
    user.locked_until = None
    if user.password_hash and passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    return success(db, user, "local", ip, user_agent)


def _login_ldap(db: Session, username: str, password: str, ip: str | None, user_agent: str | None) -> LoginResult:
    try:
        du = directory(db).authenticate(username, password)
    except DirectoryUnavailable as exc:
        log.warning("Verzeichnisdienst nicht verfügbar: %s", exc.code)
        raise fail(
            db,
            "ldap",
            username,
            ip,
            exc.code,
            status=503,
            message="Der Verzeichnisdienst ist derzeit nicht erreichbar. Eine Anmeldung mit "
            "Domänenkonto ist momentan nicht möglich.",
        ) from exc
    except AuthRejected as exc:
        raise fail(db, "ldap", username, ip, exc.code) from exc
    except DirectoryError as exc:
        raise fail(db, "ldap", username, ip, exc.code) from exc

    user = _provision(db, du, username, ip, "ldap")
    return success(db, user, "ldap", ip, user_agent)


def _provision(db: Session, du: DirectoryUser, username: str, ip: str | None, method: str) -> User:
    """Domänenbenutzer anlegen bzw. abgleichen – gemeinsam für Passwort- und Windows-Anmeldung."""
    user = db.execute(select(User).where(User.directory_id == du.directory_id)).scalar_one_or_none()
    if user is None:
        clash = db.execute(select(User).where(User.username == du.username)).scalar_one_or_none()
        if clash is not None:
            raise fail(db, method, username, ip, "username_conflict", clash)
        user = User(
            account_type="ldap",
            username=du.username,
            directory_id=du.directory_id,
            directory_dn=du.dn,
            first_name=du.first_name,
            last_name=du.last_name,
            email=du.email,
            is_active=True,
            ldap_last_sync_at=utcnow(),
        )
        db.add(user)
        db.flush()
        # Neue Domänenbenutzer erhalten keine Rollen; Freischaltung durch die Administration (AT-49).
        audit.record(
            db,
            "user.provisioned",
            audit.Actor(user.id, ip),
            object_type="user",
            object_id=user.id,
            details={"account_type": "ldap", "method": method},
        )
    else:
        sync_profile(db, user, du)
    if not user.is_active:
        raise fail(db, method, username, ip, "user_deactivated", user)
    return user


WINDOWS_FAILURE = "Die Windows-Anmeldung war nicht möglich. Bitte melden Sie sich mit Benutzername und Passwort an."


def login_kerberos(
    db: Session, token: bytes, ip: str | None, user_agent: str | None
) -> tuple[LoginResult, bytes | None]:
    """Windows-Anmeldung: Kerberos-Ticket prüfen, Benutzer im Verzeichnis nachschlagen, Sitzung anlegen."""
    cfg = get_kerberos_settings(db)
    if not (cfg.enabled and cfg.realm):
        raise AppError(404, "kerberos_disabled", "Die Windows-Anmeldung ist nicht eingeschaltet.")
    limited = rate_limited(db, "kerberos", "", ip)
    if limited:
        raise fail(
            db,
            "kerberos",
            "",
            ip,
            limited,
            status=429,
            message="Zu viele fehlgeschlagene Anmeldeversuche. Bitte versuchen Sie es später erneut.",
        )
    # Jedes Ticket nur einmal – zusätzlich zur Wiederholungssperre der Kerberos-Bibliothek.
    if not register_token(db, token):
        raise fail(db, "kerberos", "", ip, "replayed_ticket", message=WINDOWS_FAILURE)
    app_settings = get_settings()
    try:
        result = kerberos.accept(
            token, app_settings.kerberos_keytab, app_settings.kerberos_service_principal, cfg.realm
        )
    except kerberos.KerberosRejected as exc:
        raise fail(db, "kerberos", "", ip, exc.code, message=WINDOWS_FAILURE) from exc
    try:
        du, status, in_group = directory(db).lookup(result.username)
    except DirectoryUnavailable as exc:
        log.warning("Verzeichnisdienst nicht verfügbar: %s", exc.code)
        raise fail(
            db,
            "kerberos",
            result.username,
            ip,
            exc.code,
            status=503,
            message="Der Verzeichnisdienst ist derzeit nicht erreichbar. Eine Anmeldung mit "
            "Domänenkonto ist momentan nicht möglich.",
        ) from exc
    except (AuthRejected, DirectoryError) as exc:
        raise fail(db, "kerberos", result.username, ip, exc.code, message=WINDOWS_FAILURE) from exc
    if status != "ok":
        raise fail(db, "kerberos", result.username, ip, status, message=WINDOWS_FAILURE)
    if not in_group:
        raise fail(db, "kerberos", result.username, ip, "not_in_group", message=WINDOWS_FAILURE)
    user = _provision(db, du, result.username, ip, "kerberos")
    # Sitzungen aus der Windows-Anmeldung sind Domänensitzungen: gleiche LDAP-Nachprüfung wie bei Passwortanmeldung.
    return success(db, user, "ldap", ip, user_agent, method="kerberos"), result.output_token


def check_code(
    db: Session, user: User, sess: UserSession, code: str, ip: str | None, *, recovery: bool, status: int = 401
) -> bool:
    """Einmalcode prüfen; ``True``, wenn es ein Wiederherstellungscode war.

    Zu viele falsche Codes beenden die Sitzung und sperren weitere Versuche für die Person vorübergehend, auch wenn sie
    sich mit dem Passwort neu anmeldet.
    """
    settings = get_system_settings(db)
    name_hash = hmac_hex("mfa-username", user.username.lower())
    failures = db.execute(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.username_hash == name_hash,
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= utcnow() - _WINDOW,
        )
    ).scalar_one()
    actor = audit.Actor(user.id, ip)
    if failures >= settings.local_lockout_threshold:
        sessions.revoke(sess, "mfa_failed")
        audit.record(db, "auth.mfa.locked", actor, object_type="session", object_id=sess.id)
        db.commit()
        raise AppError(
            429, "mfa_locked", "Zu viele falsche Codes. Bitte versuchen Sie es in 15 Minuten mit einer neuen Anmeldung."
        )
    ok = user.mfa_secret_enc is not None and mfa.verify_code(mfa.decrypt(user.mfa_secret_enc), code, user)
    used_recovery = False
    if not ok and recovery and user.mfa_enabled:
        ok = used_recovery = mfa.consume_recovery_code(user, code)
    if not ok:
        db.add(
            LoginAttempt(
                username_hash=name_hash,
                ip_hash=hmac_hex("login-ip", ip) if ip else None,
                account_type=user.account_type,
                success=False,
                reason_code="mfa_invalid",
            )
        )
        audit.record(db, "auth.mfa.failed", actor, object_type="session", object_id=sess.id)
        db.commit()
        raise AppError(status, "mfa_invalid", "Der Code ist ungültig.", {"code": "Ungültig"})
    return used_recovery


def verify_second_factor(db: Session, user: User, sess: UserSession, code: str, ip: str | None) -> None:
    used_recovery = check_code(db, user, sess, code, ip, recovery=True)
    actor = audit.Actor(user.id, ip)
    sess.mfa_passed = True
    audit.record(
        db,
        "auth.mfa.passed",
        actor,
        object_type="session",
        object_id=sess.id,
        details={"recovery_code": used_recovery},
    )
    db.commit()


def logout(db: Session, sess: UserSession, ip: str | None) -> None:
    sessions.revoke(sess, "logout")
    audit.record(db, "auth.logout", audit.Actor(sess.user_id, ip), object_type="session", object_id=sess.id)
    db.commit()
