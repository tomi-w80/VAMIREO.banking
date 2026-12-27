"""Sicherheitsprüfung vor dem Probebetrieb (TA-X07): jeder Endpunkt mit falschen Rechten, dazu die Befunde der
Durchsicht zu 0.9.0. Alle Angaben sind frei erfunden."""

import io
import json
import logging
import re
import uuid
import zipfile

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from sqlalchemy import select, text

from app.main import app
from tests.api.test_accounts import API, IBAN, create, family, share  # noqa: F401
from tests.api.test_assignment import (  # noqa: F401
    OTHER_IBAN,
    add_rule,
    categories,
    kid,
    ok,
    overview,
    reload,
    set_parts,
    transfer,
)
from tests.api.test_extras import storage, watch  # noqa: F401
from tests.api.test_policy_coverage import PUBLIC_INTERNAL, _markers
from tests.api.test_transactions import balance, book, giro, listing, mum, scanner  # noqa: F401
from tests.conftest import login, make_role, make_user

ADMIN = f"{API}/admin"
#: Eigenes Konto und eigene Sitzung: für alle Angemeldeten offen
OWN = re.compile(rf"{API}/(auth/|notifications|bank/messages)")


def endpoints():  # noqa: ANN201
    for ctx in iter_route_contexts(app.routes):
        if isinstance(ctx.original_route, APIRoute) and ctx.path.startswith("/api/internal/"):
            markers = _markers(ctx.original_route.dependant)
            for method in sorted(ctx.methods or []):
                yield method, ctx.path, markers


ENDPOINTS = [e for e in endpoints() if (e[0], e[1]) not in PUBLIC_INTERNAL]


def call(client, method, path):  # noqa: ANN001, ANN201
    url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
    return client.request(method, url, json={} if method in ("POST", "PUT", "PATCH") else None).status_code


def test_every_endpoint_rejects_the_wrong_people(db, client_factory, family):  # noqa: F811
    """Ruft jeden Endpunkt wirklich auf: ohne Anmeldung, ohne Rolle, nur mit Verwaltungs- und nur mit Leserechten."""
    make_user(db, "ohne.rolle")
    nobody = login(client_factory(), "ohne.rolle").client
    stranger, technik, oma, mutter = client_factory(), family["technik"].client, family["oma"].client, family["mutter"]
    no_csrf = client_factory()
    no_csrf.cookies = mutter.client.cookies
    wrong = []
    assert len(ENDPOINTS) > 150
    for method, path, markers in ENDPOINTS:
        if path.endswith("/logout"):
            continue
        needs_right = any(not m.startswith("authenticated") for m in markers)
        object_right = {p for m in markers if m.startswith("object") for p in m.split(":")[1].split(",")}
        found = {"ohne Anmeldung": (call(stranger, method, path), {401})}
        if method not in ("GET", "HEAD"):
            found["ohne CSRF-Kennung"] = (call(no_csrf, method, path), {403})
        if needs_right:
            found["ohne Rolle"] = (call(nobody, method, path), {403})
        else:
            assert OWN.match(path), f"{method} {path} verlangt nur eine Anmeldung"
        if object_right:
            found["Systemadministration"] = (call(technik, method, path), {403})
            if "accounts.read" not in object_right:
                found["Mitlesen"] = (call(oma, method, path), {403})
        elif needs_right:
            found["Eltern"] = (call(mutter.client, method, path), {403})
        wrong += [f"{method} {path} {who}: {got}" for who, (got, allowed) in found.items() if got not in allowed]
    assert not wrong, "\n".join(wrong)


# ------------------------------------------------------------------------------------------------- Protokolle (TA-X05)


def test_errors_never_put_booking_data_into_the_log(mum, giro):  # noqa: F811
    from sqlalchemy.exc import DBAPIError

    from app.core.logging import JsonFormatter
    from app.db.session import get_sessionmaker

    try:
        with get_sessionmaker()() as db:
            db.execute(text("SELECT CAST(:v AS integer)"), {"v": "DE00 Erika Beispiel"})
    except DBAPIError:
        record = logging.getLogger("t").makeRecord(
            "t", logging.ERROR, "f", 1, "Fehler", (), __import__("sys").exc_info()
        )
        line = JsonFormatter().format(record)
        assert "Beispiel" not in line and "SQLSTATE 22P02" in line and "test_security.py" in line
        celery = "Task %(name)s raised unexpected: %(exc)s"
        args = ({"name": "banking.inbox", "exc": "Erika Beispiel"},)
        record = logging.getLogger("t").makeRecord(
            "celery.app.trace", logging.ERROR, "f", 1, celery, args, record.exc_info
        )
        assert "Beispiel" not in JsonFormatter().format(record)
    else:
        pytest.fail("Fehler erwartet")


def test_control_characters_are_refused_not_a_server_error(mum, giro):  # noqa: F811
    r = book(mum, giro, purpose="Ein\x00kauf")
    assert r.status_code == 400 and "nicht speichern" in r.json()["message"]
    assert mum.client.get(f"{API}/transactions", params={"q": "a\x00"}).status_code == 400


# ------------------------------------------------------------------------------------------------- Alle Konten (B-R-03)


def bell(session):  # noqa: ANN001, ANN201
    return [n["text"] for n in ok(session.client.get(f"{API}/notifications")) if n["type"] == "access"]


def test_all_accounts_cannot_be_granted_unnoticed(db, family):  # noqa: F811
    technik = family["technik"].client
    other = make_user(db, "zweit.konto")
    role = make_role(db, "harmlos", [])
    ok(technik.post(f"{ADMIN}/users/{other.id}/roles", json={"role_id": str(role.id)}), 201)
    current = next(r for r in ok(technik.get(f"{ADMIN}/roles")) if r["key"] == "harmlos")
    body = {"version": current["version"], "permissions": ["accounts.read", "accounts.all"]}
    r = technik.patch(f"{ADMIN}/roles/{role.id}", json=body)
    assert r.status_code == 400 and "Begründung" in r.json()["message"]
    # Wieder aktiviertes Benutzerkonto mit „Alle Konten“: die übrigen Eltern erfahren davon
    vater = family["vater"].id
    for active in (False, True):
        version = ok(technik.get(f"{ADMIN}/users/{vater}"))["version"]
        ok(technik.patch(f"{ADMIN}/users/{vater}", json={"version": version, "is_active": active}))
    assert any("Vater" in t and "wieder aktiviert" in t for t in bell(family["mutter"]))


# ------------------------------------------------------------------------------ Verborgene Umbuchungen (B-U-07, B-R-06)


@pytest.fixture
def pocket_money(mum, giro, kid):  # noqa: F811
    """Einnahme des Kindes, verknüpft mit einer Ausgabe auf dem ihm verborgenen Girokonto."""
    return ok(book(mum, giro, "-20.00", transfer={"account_id": kid.account["id"], "create": True}), 201)


def test_hidden_transfer_stays_hidden_in_collective_bookings_and_links(mum, giro, kid, pocket_money):  # noqa: F811
    mine = listing(kid)["items"][0]
    plain = ok(book(kid, kid.account, "20.00", "2026-01-11"), 201)
    unknown = str(uuid.uuid4())
    answers = []
    for tx in (mine, plain):
        r = kid.client.put(
            f"{API}/transactions/{tx['id']}/collective", json={"version": tx["version"], "part_ids": [unknown]}
        )
        answers.append((r.status_code, r.json()["message"]))
    assert answers[0] == answers[1] and answers[0][0] == 404
    second = create(mum, "Sparschwein", type="bargeld", opening_balance="0.00")
    share(mum, second, kid, "edit")
    out = ok(book(kid, second, "-20.00", "2026-02-20"), 201)
    pair = {"part_id": out["parts"][0]["id"], "other_part_id": mine["parts"][0]["id"]}
    r = kid.client.post(f"{API}/transfers/link", json=pair)
    assert r.status_code == 200, r.text
    # Die Buchung der Eltern bleibt bestehen und wartet wieder auf ihre Gegenbuchung
    assert transfer(reload(mum, pocket_money))["status"] == "expected"


def test_child_cannot_change_a_booking_on_a_hidden_account(mum, giro, kid):  # noqa: F811
    cash = create(mum, "Haushaltskasse", type="bargeld", opening_balance="0.00")
    out = {"account_id": cash["id"], "create": True}
    tx = ok(book(mum, kid.account, "-30.00", purpose="Automat", transfer=out), 201)
    assert balance(mum, cash)["balance"] == "30.00"
    version = reload(kid, tx)["version"]
    body = {"booking_date": "2026-01-12", "amount": "-35.00", "purpose": "Automat", "version": version}
    ok(kid.client.put(f"{API}/transactions/{tx['id']}", json=body))
    assert balance(mum, cash)["balance"] == "30.00"
    tx = reload(kid, tx)
    assert set_parts(kid, tx, {"amount": "-20.00"}, {"amount": "-15.00"}).status_code == 200
    tx = reload(kid, tx)
    ok(kid.client.delete(f"{API}/transactions/{tx['id']}?version={tx['version']}"))
    assert balance(mum, cash)["balance"] == "30.00"


def test_existing_folder_is_not_claimed_by_a_child(storage, mum, giro, kid):  # noqa: F811
    share(mum, kid.account, kid, "manage")
    (storage / "inbox" / "easybank").mkdir()
    r = watch(kid, kid.account, "easybank")
    assert r.status_code == 400 and "nicht verfügbar" in r.json()["message"]
    ok(watch(kid, kid.account, "kim"))
    ok(watch(kid, kid.account, "kim", automatic=True))
    ok(watch(mum, giro, "easybank"))


# ------------------------------------------------------------------------------------------------- Weitere Befunde


def test_guessing_codes_for_new_recovery_codes_ends_the_session(mum):  # noqa: F811
    codes = [mum.client.post(f"{API}/auth/mfa/recovery-codes", json={"code": "000000"}).status_code for _ in range(12)]
    assert codes[0] == 400 and 429 in codes and codes[-1] == 401
    assert mum.client.get(f"{API}/accounts").status_code == 401


def test_excel_file_with_huge_texts_is_refused():
    from app.domain.bank_statements import StatementFormatError
    from app.domain.statement_files import detect

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", "<workbook/>")
        zf.writestr("xl/sharedStrings.xml", b"<si/>" * 1_200_000)
    assert len(out.getvalue()) < 100_000
    with pytest.raises(StatementFormatError, match="zu viele Texte"):
        detect(out.getvalue())


@pytest.mark.parametrize("kind", ["smtp", "ldap"])
def test_stored_password_never_goes_to_a_new_server(db, admin, kind):
    from app.core.crypto import encrypt_secret
    from app.models import AuditEntry
    from app.services import ldap_config, smtp

    if kind == "smtp":
        cfg, field = smtp.get_config(db), "password"
        cfg.host, cfg.username = "alt.example.org", "x"
        cfg.password_enc = encrypt_secret("geheim", smtp.password_context())
    else:
        cfg, field = ldap_config.get_config(db), "bind_password"
        cfg.server_hosts = ["alt.example.org"]
        ldap_config.set_bind_password(cfg, "geheim")
    db.commit()
    drop = ("password_set", "bind_password_set", "ca_certificates", "updated_at")
    body = {k: v for k, v in ok(admin.client.get(f"{ADMIN}/{kind}")).items() if k not in drop}
    moved = body | ({"host": "neu.example.org"} if kind == "smtp" else {"server_hosts": ["neu.example.org"]})
    r = admin.client.put(f"{ADMIN}/{kind}", json=moved)
    assert r.status_code == 400 and r.json()["field_errors"] == {field: "Neu eingeben"}
    ok(admin.client.put(f"{ADMIN}/{kind}", json=body | {"timeout_seconds": 11}))
    version = ok(admin.client.get(f"{ADMIN}/{kind}"))["version"]
    ok(admin.client.put(f"{ADMIN}/{kind}", json=moved | {"version": version, field: "neu-geheim"}))
    logged = json.dumps(list(db.scalars(select(AuditEntry.details))))
    assert "geheim" not in logged
