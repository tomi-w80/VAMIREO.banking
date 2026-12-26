"""Konten und Kontenfreigaben (B-R-02…08, B-K-02…07, AT-08, AT-09, AT-15). Alle Angaben sind frei erfunden."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from tests.conftest import login, make_role, make_user

API = "/api/internal/v1"
IBAN = "DE89370400440532013000"  # Beispiel-IBAN aus öffentlichen Dokumentationen
OTHER_IBAN = "GB82WEST12345698765432"


def account_body(name="Haushaltskonto", **extra):
    return {
        "name": name,
        "type": "girokonto",
        "opening_balance": "1000.10",
        "opening_date": "2026-01-01",
        **extra,
    }


@pytest.fixture
def family(db, client_factory):
    """Fiktive Familie: zwei Eltern, ein Kind, eine mitlesende Person und die Systemadministration."""
    people = {}
    for name, role in (
        ("mutter", "eltern"),
        ("vater", "eltern"),
        ("kind", "kind"),
        ("oma", "mitlesen"),
        ("technik", "administrator"),
    ):
        user = make_user(db, f"{name}.test", roles=[role], first_name=name.capitalize(), last_name="Test")
        people[name] = login(client_factory(), f"{name}.test")
        people[name].id = str(user.id)
    return people


def create(session, name="Haushaltskonto", **extra):
    r = session.client.post(f"{API}/accounts", json=account_body(name, **extra))
    assert r.status_code == 201, r.text
    return r.json()


def share(session, account, person, level):
    return session.client.put(f"{API}/accounts/{account['id']}/access/{person.id}", json={"level": level})


def names(session):
    r = session.client.get(f"{API}/accounts")
    assert r.status_code == 200, r.text
    return [a["name"] for a in r.json()["accounts"]]


@pytest.mark.at("AT-09")
def test_parents_see_every_account_including_future_ones(family):
    create(family["mutter"], "Konto Mutter")
    create(family["vater"], "Konto Vater")
    assert names(family["mutter"]) == names(family["vater"]) == ["Konto Mutter", "Konto Vater"]
    assert names(family["kind"]) == names(family["oma"]) == []


@pytest.mark.at("AT-08")
def test_unshared_account_is_indistinguishable_from_missing(family):
    secret = create(family["mutter"], "Geheimes Konto", iban=IBAN)
    mine = create(family["mutter"], "Taschengeld")
    assert share(family["mutter"], mine, family["kind"], "manage").status_code == 200
    kid = family["kind"].client
    missing = uuid.uuid4()
    body = account_body("X", version=1)
    for method, path, payload in (
        ("GET", "", None),
        ("PUT", "", body),
        ("POST", "/archive", {"version": 1}),
        ("POST", "/restore", {"version": 1}),
        ("DELETE", "?version=1", None),
    ):
        a = kid.request(method, f"{API}/accounts/{secret['id']}{path}", json=payload)
        b = kid.request(method, f"{API}/accounts/{missing}{path}", json=payload)
        assert (a.status_code, a.json()) == (b.status_code, b.json()), path
        assert a.status_code == 404, path
    listing = kid.get(f"{API}/accounts")
    assert [a["name"] for a in listing.json()["accounts"]] == ["Taschengeld"]
    assert "Geheim" not in listing.text
    # Auch der Konflikt über eine doppelte IBAN nennt das fremde Konto nicht
    r = kid.put(f"{API}/accounts/{mine['id']}", json=account_body("Taschengeld", iban=IBAN, version=1))
    assert r.status_code == 400 and r.json()["code"] == "iban_unavailable"
    assert "Geheim" not in r.text


def test_total_counts_only_visible_active_accounts(family):
    a = create(family["mutter"], "A", opening_balance="1000.10")
    create(family["mutter"], "B", opening_balance="-250.05")
    create(family["mutter"], "Depot", opening_balance="99999.99", include_in_total=False)
    old = create(family["mutter"], "Alt", opening_balance="5.00")
    family["mutter"].client.post(f"{API}/accounts/{old['id']}/archive", json={"version": 1})
    r = family["mutter"].client.get(f"{API}/accounts").json()
    assert r["total"] == "750.05" and r["counted"] == 2 and len(r["accounts"]) == 4
    share(family["mutter"], a, family["kind"], "view")
    r = family["kind"].client.get(f"{API}/accounts").json()
    assert r["total"] == "1000.10" and r["counted"] == 1


def test_levels_build_on_each_other(family):
    acc = create(family["mutter"], "Taschengeld")
    kid = family["kind"].client
    url = f"{API}/accounts/{acc['id']}"
    for level, expected in (("view", 403), ("edit", 403), ("manage", 200)):
        assert share(family["mutter"], acc, family["kind"], level).status_code == 200
        assert kid.get(url).json()["level"] == level
        assert kid.put(url, json=account_body("Taschengeld", version=1)).status_code == expected, level


def test_child_cannot_share_or_create(family):
    acc = create(family["mutter"], "Taschengeld")
    share(family["mutter"], acc, family["kind"], "manage")
    kid = family["kind"]
    assert share(kid, acc, family["oma"], "view").status_code == 403
    assert kid.client.get(f"{API}/household/access").status_code == 403
    assert kid.client.get(f"{API}/household/persons/{family['mutter'].id}/accounts").status_code == 403
    assert kid.client.post(f"{API}/accounts", json=account_body()).status_code == 403


def test_read_only_role_caps_the_level(db, family):
    from app.models import AccountAccess

    acc = create(family["mutter"])
    r = share(family["mutter"], acc, family["oma"], "edit")
    assert r.status_code == 400 and "Sehen" in r.json()["message"]
    assert share(family["mutter"], acc, family["oma"], "view").status_code == 200
    # Auch eine früher vergebene höhere Stufe wirkt mit der Rolle „Mitlesen“ nur als Sehen
    db.execute(
        select(AccountAccess).where(AccountAccess.user_id == uuid.UUID(family["oma"].id))
    ).scalar_one().level = "manage"
    db.commit()
    assert family["oma"].client.get(f"{API}/accounts/{acc['id']}").json()["level"] == "view"
    r = family["oma"].client.put(f"{API}/accounts/{acc['id']}", json=account_body(version=1))
    assert r.status_code == 403


def test_revoking_access_works_immediately_and_is_audited(db, family):
    from app.models import AuditEntry

    acc = create(family["mutter"], "Taschengeld", iban=IBAN)
    share(family["mutter"], acc, family["kind"], "edit")
    assert names(family["kind"]) == ["Taschengeld"]
    assert share(family["mutter"], acc, family["kind"], None).status_code == 200
    assert names(family["kind"]) == []
    entries = db.execute(
        select(AuditEntry).where(AuditEntry.object_type == "account").order_by(AuditEntry.id)
    ).scalars()
    entries = list(entries)
    assert [e.action for e in entries] == ["account.created", "account.access.changed", "account.access.revoked"]
    assert entries[2].details == {"user_id": family["kind"].id, "old": "edit", "new": None}
    # Das Protokoll liest auch die Systemadministration: weder Namen noch Kontonummern noch Beträge
    text = family["technik"].client.get(f"{API}/admin/audit").text
    for word in ("Taschengeld", IBAN, "1000.10"):
        assert word not in text


@pytest.mark.at("AT-15")
def test_system_administration_has_no_access_to_accounts(db, family):
    from app.models import Role

    acc = create(family["mutter"])
    tech = family["technik"].client
    for path in ("accounts", f"accounts/{acc['id']}", "household/access"):
        assert tech.get(f"{API}/{path}").status_code == 403, path
    # keine Freigabe an die reine Systemadministration, keine Selbstvergabe der Rolle
    assert share(family["mutter"], acc, family["technik"], "view").status_code == 400
    role = db.execute(select(Role.id).where(Role.key == "eltern")).scalar_one()
    r = tech.post(f"{API}/admin/users/{family['technik'].id}/roles", json={"role_id": str(role), "reason": "Test"})
    assert r.status_code == 403
    listed = family["mutter"].client.get(f"{API}/household/access").json()["persons"]
    assert family["technik"].id not in [p["id"] for p in listed]


def test_parents_are_told_when_someone_gains_all_accounts(db, family):
    from app.models import Role

    make_user(db, "neu.test", first_name="Neu", last_name="Test")
    tech = family["technik"].client
    uid = next(u["id"] for u in tech.get(f"{API}/admin/users").json() if u["username"] == "neu.test")
    role = str(db.execute(select(Role.id).where(Role.key == "eltern")).scalar_one())
    r = tech.post(f"{API}/admin/users/{uid}/roles", json={"role_id": role})
    assert r.status_code == 400 and "reason" in r.json()["field_errors"]  # Begründung ist Pflicht
    assert tech.post(f"{API}/admin/users/{uid}/roles", json={"role_id": role, "reason": "Test"}).status_code == 201
    for person, count in (("mutter", 1), ("vater", 1), ("kind", 0), ("technik", 0)):
        items = family[person].client.get(f"{API}/notifications").json()
        assert len(items) == count, person
        assert all("Neu Test" in n["text"] for n in items)


def test_household_matrix(family):
    a = create(family["mutter"], "Taschengeld")
    create(family["mutter"], "Haushalt")
    share(family["mutter"], a, family["kind"], "edit")
    m = family["vater"].client.get(f"{API}/household/access").json()
    persons = {p["name"]: p for p in m["persons"]}
    assert set(persons) == {"Mutter Test", "Vater Test", "Kind Test", "Oma Test"}
    assert persons["Mutter Test"]["all_accounts"] and not persons["Kind Test"]["all_accounts"]
    assert persons["Oma Test"]["max_level"] == "view" and persons["Kind Test"]["max_level"] == "manage"
    assert persons["Vater Test"]["is_self"]
    assert [x["name"] for x in m["accounts"]] == ["Haushalt", "Taschengeld"]
    assert {"account_id": a["id"], "user_id": family["kind"].id, "level": "edit"} in m["grants"]


def test_view_as_shows_exactly_what_the_person_sees(family):
    a = create(family["mutter"], "Taschengeld")
    create(family["mutter"], "Haushalt")
    share(family["mutter"], a, family["kind"], "view")
    seen = family["mutter"].client.get(f"{API}/household/persons/{family['kind'].id}/accounts").json()
    assert seen == family["kind"].client.get(f"{API}/accounts").json()
    assert [x["name"] for x in seen["accounts"]] == ["Taschengeld"]


def test_sharing_role_without_all_accounts_stays_within_own_accounts(db, client_factory, family):
    """Eigene Rolle mit Anlegen und Freigeben, aber ohne „Alle Konten“: nur selbst verwaltete Konten."""
    make_role(db, "teilend", ["accounts.read", "accounts.write", "accounts.create", "accounts.share"])
    make_user(db, "wg.test", roles=["teilend"])
    wg = login(client_factory(), "wg.test")
    hidden = create(family["mutter"], "Haushalt")
    own = create(wg, "Eigenes Konto")
    assert names(wg) == ["Eigenes Konto"]  # selbst angelegt: sichtbar für die Person (B-R-04)
    assert "Eigenes Konto" in names(family["mutter"])
    m = wg.client.get(f"{API}/household/access")
    assert [x["name"] for x in m.json()["accounts"]] == ["Eigenes Konto"] and hidden["id"] not in m.text
    assert share(wg, hidden, family["kind"], "view").status_code == 404
    assert share(wg, own, family["kind"], "view").status_code == 200
    # „Was sieht …?“ verriete fremde Konten und bleibt Personen mit allen Konten vorbehalten
    assert wg.client.get(f"{API}/household/persons/{family['mutter'].id}/accounts").status_code == 403
    me = wg.client.get(f"{API}/auth/me").json()["user"]["id"]
    assert wg.client.put(f"{API}/accounts/{own['id']}/access/{me}", json={"level": None}).status_code == 403


def test_last_person_with_all_accounts_is_protected(db, family):
    tech = family["technik"].client
    details = {p: tech.get(f"{API}/admin/users/{family[p].id}").json() for p in ("mutter", "vater")}

    def revoke(person):
        assignment = details[person]["assignments"][0]["id"]
        return tech.delete(f"{API}/admin/users/{family[person].id}/roles/{assignment}")

    assert revoke("vater").status_code == 200
    r = revoke("mutter")
    assert r.status_code == 400 and r.json()["code"] == "last_all_accounts"
    r = tech.patch(
        f"{API}/admin/users/{family['mutter'].id}", json={"version": details["mutter"]["version"], "is_active": False}
    )
    assert r.status_code == 400 and r.json()["code"] == "last_all_accounts"
    role = next(x for x in tech.get(f"{API}/admin/roles").json() if x["key"] == "eltern")
    r = tech.patch(
        f"{API}/admin/roles/{role['id']}", json={"version": role["version"], "permissions": ["accounts.read"]}
    )
    assert r.status_code == 400 and r.json()["code"] == "last_all_accounts"
    assert names(family["mutter"]) == []


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"name": "  "}, "name"),
        ({"iban": "DE89370400440532013001"}, "iban"),
        ({"type": "aktien"}, "type"),
        ({"type": "kreditkarte", "card_last4": "4111111111111111"}, "card_last4"),
        ({"opening_balance": 12.34}, "opening_balance"),
        ({"opening_balance": "1.234"}, "opening_balance"),
        ({"opening_balance": "NaN"}, "opening_balance"),
        ({"opening_date": "2999-01-01"}, "opening_date"),
        ({"color": "#ff0000"}, "color"),
        ({"currency": "USD"}, "currency"),
    ],
)
def test_account_input_is_validated(family, change, field):
    r = family["mutter"].client.post(f"{API}/accounts", json=account_body(**change))
    assert r.status_code == 422 and field in r.json()["field_errors"], r.text


def test_iban_is_unique_and_normalized(family):
    a = create(family["mutter"], "Giro", iban="de89 3704 0044 0532 0130 00")
    assert a["iban"] == IBAN
    r = family["vater"].client.post(f"{API}/accounts", json=account_body("Doppelt", iban=IBAN))
    assert r.status_code == 400 and "Giro" in r.json()["message"]
    b = create(family["mutter"], "Zweit", iban=OTHER_IBAN)
    r = family["mutter"].client.put(
        f"{API}/accounts/{b['id']}", json=account_body("Zweit", iban=IBAN, version=b["version"])
    )
    assert r.status_code == 400 and r.json()["code"] == "iban_taken"


def test_card_digits_only_for_credit_cards(family):
    card = create(family["mutter"], "Karte", type="kreditkarte", card_last4="1234", opening_balance="-45.00")
    assert card["card_last4"] == "1234" and card["balance"] == "-45.00" and card["balance_source"] == "opening"
    assert create(family["mutter"], "Bar", type="bargeld", card_last4="1234")["card_last4"] is None


def test_archive_restore_delete(db, family):
    from app.models import Account, AccountAccess

    parent = family["mutter"].client
    acc = create(family["mutter"], "Altes Konto")
    share(family["mutter"], acc, family["kind"], "edit")
    url = f"{API}/accounts/{acc['id']}"
    assert parent.delete(f"{url}?version=1").status_code == 400  # erst archivieren
    archived = parent.post(f"{url}/archive", json={"version": 1}).json()
    assert archived["archived_at"] and archived["version"] == 2
    assert parent.post(f"{url}/restore", json={"version": 1}).status_code == 409
    restored = parent.post(f"{url}/restore", json={"version": 2}).json()
    assert restored["archived_at"] is None and restored["opening_balance"] == "1000.10"
    assert family["kind"].client.get(url).json()["level"] == "edit"  # Freigaben bleiben erhalten
    parent.post(f"{url}/archive", json={"version": 3})
    assert parent.delete(f"{url}?version=4").status_code == 200
    db.expire_all()
    assert db.execute(select(Account)).first() is None and db.execute(select(AccountAccess)).first() is None


def test_stale_version_is_rejected(family):
    acc = create(family["mutter"])
    url = f"{API}/accounts/{acc['id']}"
    assert family["mutter"].client.put(url, json=account_body("Neu", version=1)).status_code == 200
    assert family["vater"].client.put(url, json=account_body("Alt", version=1)).status_code == 409
    assert family["vater"].client.get(url).json()["name"] == "Neu"


def test_expired_role_ends_access(db, client_factory, family):
    from app.core.time import berlin_today
    from app.models import UserRoleAssignment

    acc = create(family["mutter"])
    share(family["mutter"], acc, family["kind"], "view")
    row = db.execute(
        select(UserRoleAssignment).where(UserRoleAssignment.user_id == uuid.UUID(family["kind"].id))
    ).scalar_one()
    row.valid_until = berlin_today() - timedelta(days=1)
    db.commit()
    assert family["kind"].client.get(f"{API}/accounts/{acc['id']}").status_code == 403
    # Die gespeicherte Freigabe bleibt für die Eltern sichtbar, aber als unwirksam erkennbar
    person = next(
        p
        for p in family["mutter"].client.get(f"{API}/household/access").json()["persons"]
        if p["id"] == family["kind"].id
    )
    assert person["max_level"] is None
