"""Anmeldung, Abmeldung, eigenes Profil, Zwei-Faktor-Anmeldung, Passwortänderung."""

import base64
import binascii
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.authn import mfa, sessions
from app.authn.deps import authenticated, client_ip, public_endpoint
from app.authz.permissions import OBJECT_PERMISSIONS
from app.authz.principal import Principal, load_principal
from app.core.config import get_settings
from app.core.errors import AppError, bad_request, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import UserAvatar
from app.schemas.auth import (
    AppLink,
    GrantOut,
    LoginRequest,
    MeOut,
    MeUser,
    MfaCode,
    MfaSetupOut,
    PasskeyCreate,
    PasskeyLogin,
    PasskeyOut,
    PasskeysOut,
    PasswordChange,
    RecoveryCodesOut,
    WorkspaceOut,
)
from app.schemas.common import Message
from app.services import audit, organization, passkeys, users
from app.services import auth as auth_service
from app.services import kerberos as kerberos_service
from app.services.settings import get_system_settings

router = APIRouter(prefix="/auth", tags=["Anmeldung"])


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name, token, httponly=True, secure=s.session_cookie_secure, samesite="strict", path="/"
    )


def _stage(principal: Principal) -> str:
    sess = principal.session
    if sess and sess.mfa_required and not sess.mfa_passed:
        return "mfa_required"
    if principal.user.must_change_password:
        return "password_change_required"
    if sess and sess.mfa_setup_required and not sess.mfa_passed:
        return "mfa_setup_required"
    return "full"


_AVATAR_TYPES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}
_MAX_AVATAR = 1_000_000
AVATAR_PATH = "/api/internal/v1/auth/me/avatar"


def _workspace(db: Session, principal: Principal) -> WorkspaceOut:
    s = get_system_settings(db)
    # Nur Einträge mit Adresse erscheinen (TA-Q03); Reihenfolge wie in Sys → Einstellungen gepflegt
    links = [AppLink(key=f"app-{i}", label=link.name, url=link.url) for i, link in enumerate(s.app_links) if link.url]
    avatar = db.get(UserAvatar, principal.user.id)
    return WorkspaceOut(
        organization_name=organization.display_name(db),
        app_links=links,
        avatar_url=f"{AVATAR_PATH}?v={avatar.sha256[:12]}" if avatar else None,
    )


def _me(principal: Principal, token: str, db: Session) -> MeOut:
    full = _stage(principal) == "full"
    return MeOut(
        user=MeUser.model_validate(principal.user),
        csrf_token=sessions.csrf_token_for(token),
        session_stage=_stage(principal),
        permissions=sorted(principal.permissions) if full else [],
        grants=[GrantOut(role_key=g.role_key, role_name=g.role_name, scope_type=g.scope_type) for g in principal.grants]
        if full
        else [],
        has_business_role=bool(principal.permissions & OBJECT_PERMISSIONS),
        workspace=_workspace(db, principal) if full else None,
    )


@router.post("/login", response_model=MeOut, dependencies=[Depends(public_endpoint())])
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> MeOut:
    result = auth_service.login(
        db, body.account_type, body.username, body.password, client_ip(request), request.headers.get("user-agent")
    )
    _set_cookie(response, result.token)
    return _me(load_principal(db, result.user, result.session, client_ip(request)), result.token, db)


@router.post("/passkey/options", dependencies=[Depends(public_endpoint())])
def passkey_login_options(db: Session = Depends(get_db)) -> dict[str, Any]:
    return passkeys.login_options(db)


@router.post("/passkey/login", response_model=MeOut, dependencies=[Depends(public_endpoint())])
def passkey_login(body: PasskeyLogin, request: Request, response: Response, db: Session = Depends(get_db)) -> MeOut:
    """Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (B-X-08). Der JSON-Körper verhindert, dass ein
    fremdes Formular eine Anmeldung auslöst."""
    result = passkeys.login(db, body.credential, client_ip(request), request.headers.get("user-agent"))
    _set_cookie(response, result.token)
    return _me(load_principal(db, result.user, result.session, client_ip(request)), result.token, db)


_NEGOTIATE_HEADER = {"WWW-Authenticate": "Negotiate"}


@router.post("/kerberos", response_model=MeOut, dependencies=[Depends(public_endpoint())])
def login_kerberos(request: Request, response: Response, db: Session = Depends(get_db)) -> MeOut | JSONResponse:
    """Windows-Anmeldung (SPNEGO). Ohne Ticket antwortet der Server mit 401 „Negotiate“, worauf der Browser
    auf einem Domänenrechner das Kerberos-Ticket mitsendet. Der Kopf X-VAMIREO-Login verhindert, dass fremde
    Seiten eine Anmeldung auslösen (er ist nur per Skript vom eigenen Ursprung setzbar)."""
    if request.headers.get("X-VAMIREO-Login") != "1":
        raise bad_request("Die Anfrage konnte nicht bestätigt werden.", code="csrf_failed")
    if not kerberos_service.is_active(db):
        raise AppError(404, "kerberos_disabled", "Die Windows-Anmeldung ist nicht eingeschaltet.")
    auth = request.headers.get("authorization", "")
    scheme, _, value = auth.partition(" ")
    if scheme.lower() != "negotiate" or not value.strip():
        return JSONResponse(
            {"code": "negotiate", "message": "Windows-Anmeldung wird angefordert.", "field_errors": {}},
            status_code=401,
            headers=_NEGOTIATE_HEADER,
        )
    try:
        token = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError):
        token = b""
    result, out = auth_service.login_kerberos(db, token, client_ip(request), request.headers.get("user-agent"))
    _set_cookie(response, result.token)
    if out:
        response.headers["WWW-Authenticate"] = "Negotiate " + base64.b64encode(out).decode()
    return _me(load_principal(db, result.user, result.session, client_ip(request)), result.token, db)


@router.get("/me", response_model=MeOut)
def me(request: Request, principal: Principal = Depends(authenticated("any")), db: Session = Depends(get_db)) -> MeOut:
    return _me(principal, request.state.session_token, db)


@router.post("/logout", response_model=Message)
def logout(
    request: Request,
    response: Response,
    principal: Principal = Depends(authenticated("any")),
    db: Session = Depends(get_db),
) -> Message:
    sess = db.merge(principal.active_session)
    auth_service.logout(db, sess, client_ip(request))
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return Message(message="Sie wurden abgemeldet.")


@router.post("/mfa/verify", response_model=MeOut)
def mfa_verify(
    body: MfaCode,
    request: Request,
    principal: Principal = Depends(authenticated("mfa_verify")),
    db: Session = Depends(get_db),
) -> MeOut:
    user = db.merge(principal.user)
    sess = db.merge(principal.active_session)
    auth_service.verify_second_factor(db, user, sess, body.code, principal.ip)
    return _me(load_principal(db, user, sess, principal.ip), request.state.session_token, db)


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(principal: Principal = Depends(authenticated("mfa_setup")), db: Session = Depends(get_db)) -> MfaSetupOut:
    user = db.merge(principal.user)
    if user.mfa_enabled:
        raise bad_request("Die Zwei-Faktor-Anmeldung ist bereits eingerichtet.")
    secret = mfa.new_secret()
    user.mfa_pending_secret_enc = mfa.encrypt(secret)
    db.commit()
    uri, svg = mfa.provisioning(user, secret)
    return MfaSetupOut(secret=secret, otpauth_uri=uri, qr_svg=svg)


@router.post("/mfa/enable", response_model=RecoveryCodesOut)
def mfa_enable(
    body: MfaCode, principal: Principal = Depends(authenticated("mfa_setup")), db: Session = Depends(get_db)
) -> RecoveryCodesOut:
    user = db.merge(principal.user)
    if user.mfa_enabled or not user.mfa_pending_secret_enc:
        raise bad_request("Bitte starten Sie die Einrichtung erneut.")
    secret = mfa.decrypt(user.mfa_pending_secret_enc)
    if not mfa.verify_code(secret, body.code, user):
        raise AppError(400, "mfa_invalid", "Der Code ist ungültig.", {"code": "Ungültig"})
    codes, hashes = mfa.new_recovery_codes()
    user.mfa_secret_enc = user.mfa_pending_secret_enc
    user.mfa_pending_secret_enc = None
    user.mfa_enabled = True
    user.mfa_recovery_hashes = hashes
    if principal.session is not None:
        sess = db.merge(principal.active_session)
        sess.mfa_passed = True
        sess.mfa_setup_required = False
    audit.record(db, "user.mfa_enabled", principal.actor, object_type="user", object_id=user.id)
    db.commit()
    return RecoveryCodesOut(recovery_codes=codes)


@router.post("/mfa/recovery-codes", response_model=RecoveryCodesOut)
def mfa_recovery_codes(
    body: MfaCode, principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> RecoveryCodesOut:
    """Neue Wiederherstellungscodes; die bisherigen verlieren ihre Gültigkeit. Abschalten lässt sich die
    Zwei-Faktor-Anmeldung nicht (B-X-02)."""
    user = db.merge(principal.user)
    sess = db.merge(principal.active_session)
    auth_service.check_code(db, user, sess, body.code, principal.ip, recovery=False, status=400)
    codes, user.mfa_recovery_hashes = mfa.new_recovery_codes()
    audit.record(db, "user.mfa_recovery_renewed", principal.actor, object_type="user", object_id=user.id)
    db.commit()
    return RecoveryCodesOut(recovery_codes=codes)


# --------------------------------------------------------------------------- Eigene Geräte für den Fingerabdruck


@router.get("/passkeys", response_model=PasskeysOut)
def list_passkeys(principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)) -> PasskeysOut:
    current = passkeys.site(db)
    return PasskeysOut(
        host=current.host if current else None,
        allowed=not passkeys.is_admin(db, principal.user),
        items=[PasskeyOut.model_validate(p) for p in passkeys.list_own(db, principal.user.id)],
    )


@router.post("/passkeys/options")
def passkey_options(
    body: MfaCode, principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Einrichtung beginnen. Der Code aus der App verhindert, dass an einem offen stehenden Gerät jemand anderes den
    eigenen Fingerabdruck hinterlegt."""
    user = principal.user = db.merge(principal.user)
    sess = db.merge(principal.active_session)
    options = passkeys.registration_options(db, principal)
    auth_service.check_code(db, user, sess, body.code, principal.ip, recovery=False, status=400)
    db.commit()
    return options


@router.post("/passkeys", response_model=PasskeyOut, status_code=201)
def add_passkey(
    body: PasskeyCreate, principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> PasskeyOut:
    return PasskeyOut.model_validate(passkeys.register(db, principal, body.name, body.credential))


@router.delete("/passkeys/{passkey_id}", response_model=Message)
def remove_passkey(
    passkey_id: uuid.UUID, principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> Message:
    passkeys.remove(db, principal, passkey_id)
    return Message(message="Das Gerät wurde entfernt.")


@router.post("/password", response_model=Message)
def change_password(
    body: PasswordChange, principal: Principal = Depends(authenticated("password")), db: Session = Depends(get_db)
) -> Message:
    principal.user = db.merge(principal.user)
    users.change_own_password(db, principal, body.current_password, body.new_password)
    return Message(message="Ihr Passwort wurde geändert.")


# --------------------------------------------------------------------------- Eigenes Profilbild


@router.get("/me/avatar")
def get_avatar(principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)) -> Response:
    avatar = db.get(UserAvatar, principal.user.id)
    if avatar is None:
        raise not_found()
    return Response(
        avatar.data,
        media_type=avatar.content_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/me/avatar", response_model=Message)
async def upload_avatar(
    file: UploadFile = File(...), principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> Message:
    data = await file.read(_MAX_AVATAR + 1)
    if len(data) > _MAX_AVATAR:
        raise bad_request("Das Profilbild darf höchstens 1 MB groß sein.", {"file": "Zu groß"})
    content_type = next((t for sig, t in _AVATAR_TYPES.items() if data.startswith(sig)), None)
    if content_type == "image/webp" and data[8:12] != b"WEBP":
        content_type = None
    if content_type is None:
        raise bad_request("Zulässig sind PNG, JPG oder WEBP.", {"file": "Dateityp nicht zulässig"})
    digest = hashlib.sha256(data).hexdigest()
    avatar = db.get(UserAvatar, principal.user.id)
    if avatar is None:
        db.add(UserAvatar(user_id=principal.user.id, content_type=content_type, data=data, sha256=digest))
    else:
        avatar.content_type, avatar.data, avatar.sha256, avatar.updated_at = content_type, data, digest, utcnow()
    audit.record(db, "user.avatar.updated", principal.actor, object_type="user", object_id=principal.user.id)
    db.commit()
    return Message(message="Das Profilbild wurde gespeichert.")


@router.delete("/me/avatar", response_model=Message)
def delete_avatar(principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)) -> Message:
    avatar = db.get(UserAvatar, principal.user.id)
    if avatar is not None:
        db.delete(avatar)
        audit.record(db, "user.avatar.deleted", principal.actor, object_type="user", object_id=principal.user.id)
        db.commit()
    return Message(message="Das Profilbild wurde entfernt.")
