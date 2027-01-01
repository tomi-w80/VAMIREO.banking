"""Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (B-X-08, B-X-02, TA-P02, TA-P03)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from tests.authenticator import Device
from tests.conftest import login, make_user, set_settings, totp_now

AUTH = "/api/internal/v1/auth"
ADDRESS = "https://banking.example.org"


@pytest.fixture(autouse=True)
def address(db):
    set_settings(db, app_base_url=ADDRESS)
    db.commit()


def fresh_code(db, user) -> str:
    """Code aus der App; im Test darf dasselbe Zeitfenster erneut benutzt werden."""
    from app.models import User

    db.expire_all()
    db.get(User, user.id).mfa_last_step = None
    db.commit()
    return totp_now(user.totp_secret_for_tests)


def start(db, s, user):
    return s.client.post(f"{AUTH}/passkeys/options", json={"code": fresh_code(db, user)})


def add(db, s, user, device=None, name="Handy"):
    device = device or Device()
    r = start(db, s, user)
    assert r.status_code == 200, r.text
    r = s.client.post(f"{AUTH}/passkeys", json={"name": name, "credential": device.create(r.json())})
    assert r.status_code == 201, r.text
    return device, r.json()


def enter(client, device, options=None):
    options = options or client.post(f"{AUTH}/passkey/options").json()
    r = client.post(f"{AUTH}/passkey/login", json={"credential": device.get(options)})
    if r.status_code == 200:
        client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return r


@pytest.fixture
def mum(db, client):
    user = make_user(db, "eltern.eins", roles=["eltern"], first_name="Eva")
    s = login(client, "eltern.eins")
    s.user = user
    return s


def reasons(db):
    from app.models import LoginAttempt

    db.expire_all()
    return [a.reason_code for a in db.scalars(select(LoginAttempt).order_by(LoginAttempt.created_at)) if not a.success]


# ------------------------------------------------------------------- Der normale Weg


def test_fingerprint_replaces_password_and_code(db, mum, client_factory):
    device, item = add(db, mum, mum.user, name="  Mein   Handy ")
    assert item["name"] == "Mein Handy" and item["host"] == "banking.example.org" and not item["synced"]
    phone = client_factory()
    r = enter(phone, device)
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["session_stage"] == "full" and me["user"]["username"] == "eltern.eins"
    assert "accounts.all" in me["permissions"]
    assert phone.get("/api/internal/v1/accounts").status_code == 200
    listed = phone.get(f"{AUTH}/passkeys").json()
    assert listed["allowed"] and listed["host"] == "banking.example.org" and listed["items"][0]["last_used_at"]
    # Passwort und Code bleiben als Ersatzweg
    assert login(client_factory(), "eltern.eins").me["session_stage"] == "full"


def test_audit_and_notification_without_key_material(db, mum, client_factory):
    from app.models import AuditEntry, Notification

    device, item = add(db, mum, mum.user)
    assert enter(client_factory(), device).status_code == 200
    entries = list(db.scalars(select(AuditEntry)))
    added = next(e for e in entries if e.action == "user.passkey.added")
    assert added.details == {"passkey_id": item["id"], "synced": False}
    assert any(e.action == "auth.login.success" and e.details["method"] == "passkey" for e in entries)
    note = db.scalars(select(Notification).where(Notification.user_id == mum.user.id)).one()
    assert note.link == "/konto" and "Fingerabdruck" in note.text


def test_options_name_nobody(client):
    options = client.post(f"{AUTH}/passkey/options").json()
    assert options["userVerification"] == "required" and options["allowCredentials"] == []
    assert options["rpId"] == "banking.example.org"


def test_devices_without_counter_and_synced_passkeys(db, mum, client_factory):
    device, item = add(db, mum, mum.user, Device(counts=False, synced=True))
    assert item["synced"]
    for _ in range(2):
        assert enter(client_factory(), device).status_code == 200


# ------------------------------------------------------------------- Einrichten


def test_setup_needs_a_current_code_from_the_app(db, mum):
    r = mum.client.post(f"{AUTH}/passkeys/options", json={"code": "000000"})
    assert r.status_code == 400 and r.json()["code"] == "mfa_invalid" and "challenge" not in r.text


def test_setup_is_bound_to_session_purpose_and_time(db, mum, client_factory, monkeypatch):
    from app.services import passkeys

    options = start(db, mum, mum.user).json()
    device = Device()
    body = {"name": "Handy", "credential": device.create(options)}
    other = login(client_factory(), "eltern.eins")
    assert other.client.post(f"{AUTH}/passkeys", json=body).status_code == 400
    # Eine Aufgabe der Anmeldeseite reicht nicht zum Einrichten
    foreign = {**options, "challenge": mum.client.post(f"{AUTH}/passkey/options").json()["challenge"]}
    r = mum.client.post(f"{AUTH}/passkeys", json={"name": "Handy", "credential": device.create(foreign)})
    assert r.status_code == 400
    real = passkeys.utcnow
    monkeypatch.setattr(passkeys, "utcnow", lambda: real() + timedelta(minutes=6))
    assert mum.client.post(f"{AUTH}/passkeys", json=body).status_code == 400
    monkeypatch.undo()
    assert mum.client.post(f"{AUTH}/passkeys", json=body).status_code == 201
    # Jede Aufgabe nur einmal
    assert mum.client.post(f"{AUTH}/passkeys", json=body).status_code == 400


def test_setup_rejects_other_origin_missing_verification_and_duplicates(db, mum):
    for device in (Device(origin="https://banking.example.org.evil.example"), Device(verifies_person=False)):
        options = start(db, mum, mum.user).json()
        r = mum.client.post(f"{AUTH}/passkeys", json={"name": "Handy", "credential": device.create(options)})
        assert r.status_code == 400
    device, _ = add(db, mum, mum.user)
    options = start(db, mum, mum.user).json()
    assert len(options["excludeCredentials"]) == 1
    r = mum.client.post(f"{AUTH}/passkeys", json={"name": "Noch einmal", "credential": device.create(options)})
    assert r.status_code == 400 and "schon eingerichtet" in r.json()["message"]


def test_number_of_devices_is_limited(db, mum, monkeypatch):
    from app.services import passkeys

    monkeypatch.setattr(passkeys, "MAX_PER_USER", 1)
    add(db, mum, mum.user)
    assert start(db, mum, mum.user).status_code == 400


@pytest.mark.parametrize("url", ["", "http://banking.example.org", "https://192.168.1.10"])
def test_needs_a_https_address_with_a_name(db, mum, client, url):
    set_settings(db, app_base_url=url)
    db.commit()
    assert client.get("/api/public/v1/branding").json()["passkey_host"] is None
    assert mum.client.get(f"{AUTH}/passkeys").json()["host"] is None
    assert client.post(f"{AUTH}/passkey/options").status_code == 404
    assert start(db, mum, mum.user).status_code == 404


# ------------------------------------------------------------------- Missbrauch


def test_an_answer_works_only_once(db, mum, client_factory):
    device, _ = add(db, mum, mum.user, Device(counts=False))
    phone = client_factory()
    options = phone.post(f"{AUTH}/passkey/options").json()
    body = {"credential": device.get(options)}
    assert phone.post(f"{AUTH}/passkey/login", json=body).status_code == 200
    assert client_factory().post(f"{AUTH}/passkey/login", json=body).status_code == 401
    assert reasons(db) == ["invalid_challenge"]


def test_rejects_expired_forged_and_malformed_answers(db, mum, client_factory, monkeypatch):
    from app.services import passkeys

    device, _ = add(db, mum, mum.user)
    c = client_factory()
    options = c.post(f"{AUTH}/passkey/options").json()
    real = passkeys.utcnow
    monkeypatch.setattr(passkeys, "utcnow", lambda: real() + timedelta(minutes=6))
    assert enter(c, device, options).status_code == 401
    monkeypatch.undo()
    # selbst ausgedachte Aufgabe
    assert enter(c, device, {**options, "challenge": "A" * 86}).status_code == 401
    # fremder Schlüssel unter bekannter Kennung
    thief = Device(credential_id=device.credential_id)
    thief.counter = 50
    assert enter(c, thief).status_code == 401
    for bad in ({}, {"response": None}, {"response": {"clientDataJSON": "%%%"}}, {"response": {"clientDataJSON": 5}}):
        assert c.post(f"{AUTH}/passkey/login", json={"credential": bad}).status_code == 401
    good = device.get(c.post(f"{AUTH}/passkey/options").json())
    good["response"]["authenticatorData"] = "AAAA"
    assert c.post(f"{AUTH}/passkey/login", json={"credential": good}).status_code == 401
    assert "invalid_assertion" in reasons(db)


def test_rejects_missing_verification_other_origin_and_copied_key(db, mum, client_factory):
    device, _ = add(db, mum, mum.user)
    c = client_factory()
    device.verifies_person = False
    assert enter(c, device).status_code == 401
    device.verifies_person, device.origin = True, "https://evil.example"
    assert enter(c, device).status_code == 401
    device.origin = ADDRESS
    assert enter(c, device).status_code == 200
    # Zähler fällt zurück: Der Schlüssel wurde vermutlich kopiert
    device.counter = 1
    assert enter(client_factory(), device).status_code == 401


def test_failures_are_rate_limited(db, client):
    set_settings(db, login_rate_limit_per_ip=5)
    db.commit()
    codes = [enter(client, Device()).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_foreign_pages_cannot_trigger_a_login(db, mum, client_factory):
    """Formulare fremder Seiten können kein JSON senden; ohne passenden Inhaltstyp wird nichts angenommen."""
    import json

    device, _ = add(db, mum, mum.user)
    c = client_factory()
    body = json.dumps({"credential": device.get(c.post(f"{AUTH}/passkey/options").json())})
    r = c.post(f"{AUTH}/passkey/login", content=body, headers={"Content-Type": "text/plain"})
    assert r.status_code == 422


# ------------------------------------------------------------------- Dieselben Bedingungen wie sonst


def test_deactivated_person_stays_out(db, mum, client_factory):
    from app.models import User

    device, _ = add(db, mum, mum.user)
    db.expire_all()
    db.get(User, mum.user.id).is_active = False
    db.commit()
    assert enter(client_factory(), device).status_code == 401
    assert reasons(db) == ["user_deactivated"]


def test_start_password_must_still_be_changed(db, mum, client_factory):
    from app.models import User

    device, _ = add(db, mum, mum.user)
    db.expire_all()
    db.get(User, mum.user.id).must_change_password = True
    db.commit()
    c = client_factory()
    assert enter(c, device).json()["session_stage"] == "password_change_required"
    assert c.get("/api/internal/v1/accounts").status_code == 403


def test_administration_always_needs_password_and_code(db, admin):
    assert admin.client.get(f"{AUTH}/passkeys").json()["allowed"] is False
    r = start(db, admin, admin.user)
    assert r.status_code == 400 and "Verwaltungsrechten" in r.json()["message"]


def test_later_admin_role_gives_nothing_to_a_passkey_session(db, mum, client_factory):
    from app.models import Role, UserRoleAssignment

    device, _ = add(db, mum, mum.user)
    phone = client_factory()
    assert enter(phone, device).status_code == 200
    role = db.execute(select(Role).where(Role.key == "administrator")).scalar_one()
    db.add(UserRoleAssignment(user_id=mum.user.id, role_id=role.id, scope_type="global", reason="Test"))
    db.commit()
    # laufende Sitzung: keine Verwaltungsrechte, auch nicht, nachdem das Gerät entfernt wurde
    for _ in range(2):
        me = phone.get(f"{AUTH}/me").json()
        assert "accounts.all" in me["permissions"] and not [p for p in me["permissions"] if p.startswith("system.")]
        assert phone.get("/api/internal/v1/admin/users").status_code == 403
        items = phone.get(f"{AUTH}/passkeys").json()
        assert items["allowed"] is False
        for i in items["items"]:
            assert phone.delete(f"{AUTH}/passkeys/{i['id']}").status_code == 200
    assert enter(client_factory(), device).status_code == 401
    # mit Passwort und Code dagegen schon
    assert mum.client.get("/api/internal/v1/admin/users").status_code == 200


def test_admin_role_blocks_the_next_passkey_login(db, mum, client_factory):
    from app.models import Role, UserRoleAssignment

    device, _ = add(db, mum, mum.user)
    role = db.execute(select(Role).where(Role.key == "administrator")).scalar_one()
    db.add(UserRoleAssignment(user_id=mum.user.id, role_id=role.id, scope_type="global", reason="Test"))
    db.commit()
    r = enter(client_factory(), device)
    assert r.status_code == 403 and "Verwaltungsrechten" in r.json()["message"]


# ------------------------------------------------------------------- Entfernen


def test_removed_device_is_out_at_once(db, mum, client_factory):
    device, item = add(db, mum, mum.user)
    phone = client_factory()
    assert enter(phone, device).status_code == 200
    # Fremde Personen erreichen das Gerät nicht
    make_user(db, "kind.eins", roles=["kind"])
    kid = login(client_factory(), "kind.eins")
    assert kid.client.get(f"{AUTH}/passkeys").json()["items"] == []
    assert kid.client.delete(f"{AUTH}/passkeys/{item['id']}").status_code == 404
    assert mum.client.delete(f"{AUTH}/passkeys/{item['id']}").status_code == 200
    assert phone.get(f"{AUTH}/me").status_code == 401
    assert mum.client.get(f"{AUTH}/me").status_code == 200
    r = enter(client_factory(), device)
    assert r.status_code == 401 and "nicht mehr eingerichtet" in r.json()["message"]


def test_reset_of_second_factor_removes_all_devices(db, mum, admin, client_factory):
    device, _ = add(db, mum, mum.user)
    assert admin.client.post(f"/api/internal/v1/admin/users/{mum.user.id}/mfa-reset").status_code == 200
    assert enter(client_factory(), device).status_code == 401
    assert reasons(db)[-1] == "unknown_passkey"


def test_restore_removes_all_devices(db, mum, client_factory):
    from app.services import restore

    device, _ = add(db, mum, mum.user)
    db.expire_all()
    assert restore.settle(db)["passkeys"] == 1
    assert enter(client_factory(), device).status_code == 401


# ------------------------------------------------------------------- Verzeichnisdienst bleibt maßgeblich


@pytest.fixture
def domain_person(db, client_factory, monkeypatch):
    """Domänenkonto mit eingerichtetem Gerät; das Verzeichnis ist hier nachgebildet (echtes AD: tests/ldap)."""
    from app.authn.directory import RevalidationResult
    from app.core.time import utcnow
    from app.models import Passkey, User
    from app.services import passkeys

    class Fake:
        answer: object = RevalidationResult("ok")

        def revalidate(self, _directory_id):
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

    fake = Fake()
    monkeypatch.setattr(passkeys, "directory", lambda _db: fake)
    user = make_user(db, "domaene.person", roles=["eltern"], account_type="ldap")
    device = Device(counts=False)
    options = {"user": {"id": "eA"}, "rp": {"id": "banking.example.org"}, "challenge": "x"}
    import cbor2
    from webauthn.helpers import base64url_to_bytes

    auth_data = cbor2.loads(base64url_to_bytes(device.create(options)["response"]["attestationObject"]))["authData"]
    db.add(
        Passkey(
            user_id=user.id,
            credential_id=device.credential_id,
            public_key=auth_data[37 + 16 + 2 + 32 :],
            host="banking.example.org",
            name="Handy",
            created_at=utcnow(),
        )
    )
    db.commit()
    assert db.get(User, user.id).mfa_enabled
    return fake, device


def test_directory_decides_about_domain_accounts(db, domain_person, client_factory):
    from app.authn.directory import DirectoryUnavailable, RevalidationResult
    from app.models import UserSession

    fake, device = domain_person
    assert enter(client_factory(), device).status_code == 200
    db.expire_all()
    assert db.scalars(select(UserSession)).one().auth_method == "ldap"  # weiter laufend nachgeprüft
    for status in ("account_disabled", "account_expired", "not_found", "not_in_group"):
        fake.answer = RevalidationResult(status)
        assert enter(client_factory(), device).status_code == 401
        assert reasons(db)[-1] == status
    fake.answer = DirectoryUnavailable("unavailable")
    assert enter(client_factory(), device).status_code == 503
