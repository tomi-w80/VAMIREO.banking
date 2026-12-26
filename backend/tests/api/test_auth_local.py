"""Lokale Konten, Sitzungen, CSRF, MFA (AT-38, SI-01, AUTH-01 §5.5)."""

import pytest
from sqlalchemy import select

from tests.conftest import PASSWORD, login, make_role, make_user, totp_now

LOGIN = "/api/internal/v1/auth/login"
ME = "/api/internal/v1/auth/me"


def _login(client, username, password=PASSWORD, account_type="local"):
    return client.post(LOGIN, json={"account_type": account_type, "username": username, "password": password})


@pytest.mark.at("AT-38")
def test_local_login_and_internal_rights(db, client):
    make_role(db, "protokoll", ["audit.read"])
    make_user(db, "lokal.person", roles=["protokoll"])
    s = login(client, "lokal.person")
    assert s.me["session_stage"] == "full"
    assert "audit.read" in s.me["permissions"]
    assert client.get(ME).json()["user"]["username"] == "lokal.person"


def test_session_cookie_flags(db, client):
    make_user(db, "keks.person")
    r = _login(client, "keks.person")
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("__Host-vr_session=")
    for flag in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
        assert flag.lower() in cookie.lower()
    assert "domain" not in cookie.lower()


def test_wrong_password_and_unknown_user_give_same_message(db, client):
    make_user(db, "bekannt.person")
    a = _login(client, "bekannt.person", "falsch-falsch-falsch")
    b = _login(client, "unbekannt.person", "falsch-falsch-falsch")
    c = _login(client, "bekannt.person", PASSWORD, account_type="ldap")
    assert a.status_code == b.status_code == 401
    assert a.json()["message"] == b.json()["message"]
    # Kontotyp ldap ist nicht konfiguriert: kein Rückschluss auf lokale Konten
    assert c.status_code in (401, 503)


def test_local_lockout_after_threshold(db, client):
    make_user(db, "sperr.person")
    for _ in range(5):
        assert _login(client, "sperr.person", "falsch-falsch-falsch").status_code == 401
    r = _login(client, "sperr.person")
    assert r.status_code in (401, 429)
    from app.models import User

    db.expire_all()
    assert db.execute(select(User).where(User.username == "sperr.person")).scalar_one().locked_until is not None


def test_csrf_required_for_state_changes(db, client):
    make_user(db, "csrf.person")
    login(client, "csrf.person")
    token = client.headers.pop("X-CSRF-Token")
    r = client.post("/api/internal/v1/auth/logout")
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    client.headers["X-CSRF-Token"] = token
    assert client.post("/api/internal/v1/auth/logout").status_code == 200
    assert client.get(ME).status_code == 401


def test_logout_invalidates_session_server_side(db, client_factory):
    make_user(db, "abmelde.person")
    c = client_factory()
    login(c, "abmelde.person")
    cookie = dict(c.cookies)
    assert c.post("/api/internal/v1/auth/logout").status_code == 200
    replay = client_factory()
    replay.cookies.update(cookie)
    assert replay.get(ME).status_code == 401


def test_idle_timeout(db, client):
    from datetime import timedelta

    from app.core.time import utcnow
    from app.models import UserSession

    make_user(db, "leerlauf.person")
    login(client, "leerlauf.person")
    sess = db.execute(select(UserSession)).scalar_one()
    sess.idle_expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    r = client.get(ME)
    assert r.status_code == 401 and r.json()["code"] == "session_expired"


def test_must_change_password_blocks_other_endpoints(db, client):
    from app.models import User

    make_role(db, "protokoll", ["audit.read"])
    user = make_user(db, "neu.person", roles=["protokoll"], mfa=False)
    db.get(User, user.id).must_change_password = True
    db.commit()
    s = login(client, "neu.person", second_factor=False)
    assert s.me["session_stage"] == "password_change_required"
    assert s.me["permissions"] == []
    assert client.get("/api/internal/v1/notifications").json()["code"] == "password_change_required"
    weak = client.post("/api/internal/v1/auth/password", json={"current_password": PASSWORD, "new_password": "kurz"})
    assert weak.status_code == 400
    ok = client.post(
        "/api/internal/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "Ganz-Neues-Passwort-2026"},
    )
    assert ok.status_code == 200, ok.text
    assert client.get(ME).json()["session_stage"] == "mfa_setup_required"


def test_password_reset_with_second_factor_does_not_lock_out(db, client):
    """Nach einer Passwortrücksetzung: erst der Code, dann der Passwortwechsel (die Schritte blockieren sich nicht)."""
    from app.models import User

    user = make_user(db, "zurueck.person")
    db.get(User, user.id).must_change_password = True
    db.commit()
    s = login(client, "zurueck.person", second_factor=False)
    assert s.me["session_stage"] == "mfa_required"
    body = {"current_password": PASSWORD, "new_password": "Ganz-Neues-Passwort-2026"}
    assert client.post("/api/internal/v1/auth/password", json=body).status_code == 401
    r = client.post("/api/internal/v1/auth/mfa/verify", json={"code": totp_now(user.totp_secret_for_tests)})
    assert r.status_code == 200 and r.json()["session_stage"] == "password_change_required"
    assert client.post("/api/internal/v1/auth/password", json=body).status_code == 200
    assert client.get(ME).json()["session_stage"] == "full"


@pytest.mark.parametrize("role", ["administrator", "eltern", "kind", "mitlesen", None])
def test_second_factor_is_mandatory_for_everyone(db, client, role):
    """Zwei-Faktor gilt für jede Person bei jeder Anmeldung (B-X-02, AT-17)."""
    import pyotp

    make_user(db, "ohne.mfa", roles=[role] if role else [], mfa=False)
    s = login(client, "ohne.mfa", second_factor=False)
    assert s.me["session_stage"] == "mfa_setup_required"
    assert s.me["permissions"] == [] and s.me["workspace"] is None
    for path in ("admin/users", "accounts", "household/access", "notifications"):
        assert client.get(f"/api/internal/v1/{path}").json()["code"] == "mfa_setup_required", path
    setup = client.post("/api/internal/v1/auth/mfa/setup").json()
    assert setup["qr_svg"].startswith("<svg")
    assert client.post("/api/internal/v1/auth/mfa/enable", json={"code": "000000"}).status_code == 400
    r = client.post("/api/internal/v1/auth/mfa/enable", json={"code": pyotp.TOTP(setup["secret"]).now()})
    assert len(r.json()["recovery_codes"]) == 10  # TA-P02
    assert client.get("/api/internal/v1/notifications").status_code == 200


def test_every_login_asks_for_the_code(db, client_factory):
    make_user(db, "immer.person", roles=["eltern"])
    c = client_factory()
    login(c, "immer.person")
    assert c.post("/api/internal/v1/auth/logout").status_code == 200
    # derselbe Browser: kein „Gerät merken“
    assert login(c, "immer.person", second_factor=False).me["session_stage"] == "mfa_required"
    assert c.get("/api/internal/v1/accounts").json()["code"] == "mfa_required"


def test_second_factor_cannot_be_disabled(db, client):
    user = make_user(db, "aus.person")
    login(client, "aus.person")
    r = client.post("/api/internal/v1/auth/mfa/disable", json={"code": totp_now(user.totp_secret_for_tests)})
    assert r.status_code == 404


def test_wrong_codes_lock_the_second_factor(db, client_factory):
    """Mit bekanntem Passwort lassen sich Codes nicht durchprobieren, auch nicht über neue Anmeldungen."""
    user = make_user(db, "raten.person")
    verify = "/api/internal/v1/auth/mfa/verify"
    a = client_factory()
    login(a, "raten.person", second_factor=False)
    for _ in range(3):
        assert a.post(verify, json={"code": "000000"}).status_code == 401
    b = client_factory()
    login(b, "raten.person", second_factor=False)
    for _ in range(2):
        assert b.post(verify, json={"code": "000000"}).status_code == 401
    r = b.post(verify, json={"code": totp_now(user.totp_secret_for_tests)})
    assert r.status_code == 429 and r.json()["code"] == "mfa_locked"
    assert b.get(ME).status_code == 401  # Sitzung beendet


def test_recovery_codes_can_be_renewed(db, client_factory):
    c = client_factory()
    user = make_user(db, "codes.person")
    login(c, "codes.person", second_factor=False)
    secret = user.totp_secret_for_tests
    url = "/api/internal/v1/auth/mfa/recovery-codes"
    assert c.post(url, json={"code": totp_now(secret)}).status_code == 401  # erst vollständig anmelden
    assert c.post("/api/internal/v1/auth/mfa/verify", json={"code": totp_now(secret)}).status_code == 200
    assert c.post(url, json={"code": "000000"}).status_code == 400
    new = c.post(url, json={"code": totp_now(secret, 1)}).json()["recovery_codes"]
    assert len(new) == 10
    d = client_factory()
    login(d, "codes.person", second_factor=False)
    assert d.post("/api/internal/v1/auth/mfa/verify", json={"code": new[0]}).status_code == 200


def test_login_form_detects_account_type(db, client):
    """Ein Formular: ohne Angabe der Kontoart wird ein lokales Konto erkannt (TA-A02)."""
    make_user(db, "auto.person")
    r = client.post(LOGIN, json={"username": "auto.person", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["user"]["account_type"] == "local"
    r = client.post(LOGIN, json={"username": "gibt.es.nicht", "password": PASSWORD})
    assert r.status_code == 401


def test_totp_code_cannot_be_replayed(db, client_factory):
    user = make_user(db, "replay.person", mfa=True)
    secret = user.totp_secret_for_tests
    code = totp_now(secret)
    a = client_factory()
    assert login(a, "replay.person", second_factor=False).me["session_stage"] == "mfa_required"
    assert a.post("/api/internal/v1/auth/mfa/verify", json={"code": code}).status_code == 200
    b = client_factory()
    login(b, "replay.person", second_factor=False)
    r = b.post("/api/internal/v1/auth/mfa/verify", json={"code": code})
    assert r.status_code == 401


def test_recovery_code_single_use(db, client_factory):
    import pyotp

    make_user(db, "wieder.person", roles=["kind"], mfa=False)
    c = client_factory()
    login(c, "wieder.person", second_factor=False)
    secret = c.post("/api/internal/v1/auth/mfa/setup").json()["secret"]
    codes = c.post("/api/internal/v1/auth/mfa/enable", json={"code": pyotp.TOTP(secret).now()}).json()["recovery_codes"]
    d = client_factory()
    login(d, "wieder.person", second_factor=False)
    assert d.post("/api/internal/v1/auth/mfa/verify", json={"code": codes[0]}).status_code == 200
    e = client_factory()
    login(e, "wieder.person", second_factor=False)
    assert e.post("/api/internal/v1/auth/mfa/verify", json={"code": codes[0]}).status_code == 401


def test_no_secrets_in_me_response(admin):
    body = admin.client.get(ME).text
    for word in ("password_hash", "mfa_secret", "argon2", "token_hash"):
        assert word not in body
