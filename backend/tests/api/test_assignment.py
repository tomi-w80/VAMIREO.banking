"""Kategorien, Aufteilung, Regeln und Umbuchungen (B-U, B-C, AT-08, AT-10, AT-11, AT-12, AT-14). Frei erfunden."""

from uuid import UUID

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from tests.api.test_accounts import API, OTHER_IBAN, create, family, share  # noqa: F401
from tests.api.test_transactions import apply, balance, book, giro, listing, mum, preview, scanner  # noqa: F401
from tests.conftest import login, make_user
from tests.statements import IBAN, camt053, volksbank_csv


@pytest.fixture
def card(mum):  # noqa: F811
    return create(mum, "Kreditkarte", type="kreditkarte", opening_balance="0.00")


@pytest.fixture
def savings(mum):  # noqa: F811
    return create(mum, "Sparkonto", type="tagesgeld", iban=OTHER_IBAN, opening_balance="0.00")


@pytest.fixture
def kid(family, mum):  # noqa: F811
    """Kind mit eigenem Konto, das auch die Eltern sehen."""
    account = create(mum, "Taschengeldkonto", iban=OTHER_IBAN, opening_balance="0.00")
    assert share(mum, account, family["kind"], "edit").status_code in (200, 204)
    family["kind"].account = account
    return family["kind"]


def ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def categories(session):
    return {c["name"]: c for c in ok(session.client.get(f"{API}/categories"))["categories"]}


def reload(session, tx):
    return ok(session.client.get(f"{API}/transactions/{tx['id']}"))


def set_parts(session, tx, *parts):
    body = {"version": tx["version"], "parts": [{"amount": tx["amount"], **p} for p in parts]}
    return session.client.put(f"{API}/transactions/{tx['id']}/parts", json=body)


def rule_body(**extra):
    return {"name": "Regel", **extra}


def add_rule(session, **extra):
    return ok(session.client.post(f"{API}/rules", json=rule_body(**extra)), 201)


def overview(session):
    return ok(session.client.get(f"{API}/transfers"))


def transfer(tx, index=0):
    return tx["parts"][index]["transfer"]


def giro_import(session, account, *rows, iban=IBAN):
    """CAMT-Auszug übernehmen; rows: (Datum, Betrag, Name, Zweck, Referenz[, IBAN der Gegenseite])."""
    data = camt053(rows, iban=iban)
    imp = preview(session, data, account)
    return ok(apply(session, imp, confirm=True))


# --------------------------------------------------------------------------------------------- Kategorien


def test_default_categories_have_two_levels(mum):  # noqa: F811
    found = categories(mum)
    assert found["Supermarkt"]["parent_id"] == found["Lebensmittel"]["id"]
    assert found["Lebensmittel"]["parent_id"] is None and found["Einkommen"]["direction"] == "in"


def test_deleted_default_categories_do_not_return(mum, owner_engine):  # noqa: F811
    from app.services.bootstrap import sync_catalog

    pet = categories(mum)["Haustiere"]
    ok(mum.client.delete(f"{API}/categories/{pet['id']}?version={pet['version']}"))
    with owner_engine.begin() as c:
        sync_catalog(c)
    assert "Haustiere" not in categories(mum)


def test_category_tree_is_maintained(mum):  # noqa: F811
    base = {"direction": "out", "color": "rot", "icon": "gift"}
    c = categories(mum)
    url = f"{API}/categories"
    ok(mum.client.post(url, json={**base, "name": " Hobby  Holz ", "parent_id": c["Freizeit"]["id"]}), 201)
    hobby = categories(mum)["Hobby Holz"]
    assert hobby["parent_id"] == c["Freizeit"]["id"]
    # doppelter Name unter derselben Hauptkategorie, dritte Ebene, Hauptkategorie mit Kindern verschieben
    for body in (
        {**base, "name": "hobby holz", "parent_id": c["Freizeit"]["id"]},
        {**base, "name": "Zu tief", "parent_id": hobby["id"]},
        {**base, "name": "Symbol", "icon": "unbekannt"},
        {**base, "name": " "},
    ):
        assert mum.client.post(url, json=body).status_code in (400, 422)
    move = {**base, "name": "Wohnen", "parent_id": c["Reisen"]["id"], "version": c["Wohnen"]["version"]}
    assert mum.client.put(f"{url}/{c['Wohnen']['id']}", json=move).status_code == 400
    # verschieben und veraltete Fassung
    body = {**base, "name": "Holz", "parent_id": c["Kinder"]["id"], "version": hobby["version"]}
    ok(mum.client.put(f"{url}/{hobby['id']}", json=body))
    assert categories(mum)["Holz"]["parent_id"] == c["Kinder"]["id"]
    assert mum.client.put(f"{url}/{hobby['id']}", json=body).status_code == 409


def test_used_categories_are_merged_or_deactivated_but_not_deleted(mum, giro):  # noqa: F811
    c = categories(mum)
    tx = ok(book(mum, giro, category_id=c["Apotheke"]["id"]), 201)
    rule = add_rule(mum, text="arzt", category_id=c["Arzt"]["id"])
    url = f"{API}/categories"
    assert categories(mum)["Apotheke"]["transactions"] == 1
    for name in ("Apotheke", "Arzt", "Gesundheit"):
        assert mum.client.delete(f"{url}/{c[name]['id']}?version={c[name]['version']}").status_code == 400
    # deaktiviert: bleibt an der Buchung, ist aber nicht neu wählbar
    r = mum.client.put(
        f"{url}/{c['Gesundheit']['id']}/active", json={"version": c["Gesundheit"]["version"], "active": False}
    )
    assert ok(r)
    now = categories(mum)
    assert not now["Apotheke"]["is_active"]
    assert book(mum, giro, category_id=c["Apotheke"]["id"]).status_code == 400
    assert set_parts(mum, tx, {"id": tx["parts"][0]["id"], "category_id": c["Apotheke"]["id"]}).status_code == 200
    r = mum.client.put(f"{url}/{c['Arzt']['id']}/active", json={"version": now["Arzt"]["version"], "active": True})
    assert r.status_code == 400  # erst die Hauptkategorie
    # Hauptkategorie mit Unterkategorien nur in eine andere Hauptkategorie
    merge = {"version": now["Gesundheit"]["version"], "target_id": c["Supermarkt"]["id"]}
    assert mum.client.post(f"{url}/{c['Gesundheit']['id']}/merge", json=merge).status_code == 400
    ok(mum.client.post(f"{url}/{c['Gesundheit']['id']}/merge", json={**merge, "target_id": c["Sonstiges"]["id"]}))
    after = categories(mum)
    assert "Gesundheit" not in after and after["Apotheke"]["parent_id"] == c["Sonstiges"]["id"]
    ok(
        mum.client.post(
            f"{url}/{c['Arzt']['id']}/merge",
            json={"version": after["Arzt"]["version"], "target_id": c["Sport"]["id"]},
        )
    )
    assert ok(mum.client.get(f"{API}/rules"))[0]["category_id"] == c["Sport"]["id"] != rule["category_id"]


def test_category_counts_only_cover_visible_accounts(family, mum, giro, kid):  # noqa: F811
    c = categories(mum)["Sport"]
    ok(book(mum, giro, category_id=c["id"]), 201)
    ok(book(mum, kid.account, category_id=c["id"]), 201)
    assert categories(mum)["Sport"]["transactions"] == 2
    seen = ok(kid.client.get(f"{API}/categories"))
    assert not seen["complete"] and categories(kid)["Sport"]["transactions"] == 1
    # Kinder pflegen keine Kategorien
    body = {"name": "x", "direction": "out", "color": "rot", "icon": "gift"}
    assert kid.client.post(f"{API}/categories", json=body).status_code == 403


# --------------------------------------------------------------------------------------------- Aufteilen


@pytest.mark.at("AT-12")
def test_split_loan_payment_into_repayment_and_interest(mum, giro):  # noqa: F811
    loan = create(mum, "Darlehen", type="darlehen", opening_balance="-5000.00")
    interest = categories(mum)["Kreditzinsen"]["id"]
    tx = ok(book(mum, giro, "-500.00"), 201)
    pay = {"amount": "-420.00", "transfer": {"account_id": loan["id"], "create": True}}
    wrong = set_parts(mum, tx, pay, {"amount": "-79.99", "category_id": interest})
    assert wrong.status_code == 400 and wrong.json()["code"] == "sum" and "-0,01" in wrong.json()["message"]
    done = ok(set_parts(mum, tx, pay, {"amount": "-80.00", "category_id": interest, "note": "Januar"}))
    assert [p["amount"] for p in done["parts"]] == ["-420.00", "-80.00"]
    assert transfer(done)["status"] == "linked" and transfer(done)["account_name"] == "Darlehen"
    assert balance(mum, loan)["balance"] == "-4580.00" and balance(mum, giro)["balance"] == "500.10"
    # Gesamtsicht: nur die Zinsen sind Ausgabe. Nur das Girokonto: die ganze Rate geht ab (B-U-05)
    page = listing(mum)
    assert (page["sum_in"], page["sum_out"], page["neutral"]) == ("0.00", "-80.00", 2)
    assert listing(mum, account_id=giro["id"])["sum_out"] == "-500.00"
    assert listing(mum, category=interest)["sum_out"] == "-80.00"
    # Betrag einer aufgeteilten Buchung erst nach dem Zusammenlegen ändern
    body = {"booking_date": "2026-01-10", "amount": "-1.00", "purpose": "x", "version": done["version"]}
    assert mum.client.put(f"{API}/transactions/{tx['id']}", json=body).status_code == 400
    # Zusammenlegen entfernt auch die angelegte Gegenbuchung
    joined = ok(set_parts(mum, done, {"category_id": interest}))
    assert len(joined["parts"]) == 1 and balance(mum, loan)["balance"] == "-5000.00"


def test_database_rejects_a_wrong_sum(db, mum, giro):  # noqa: F811
    tx = ok(book(mum, giro), 201)
    db.execute(text("UPDATE transaction_parts SET amount = -9.99 WHERE transaction_id = :i"), {"i": tx["id"]})
    with pytest.raises(IntegrityError, match="Teilbeträge"):
        db.commit()


def test_parts_reject_stale_foreign_and_empty_input(mum, giro):  # noqa: F811
    a, b = ok(book(mum, giro), 201), ok(book(mum, giro), 201)
    assert set_parts(mum, a, {"id": b["parts"][0]["id"]}).status_code == 409
    assert set_parts(mum, a, {}, {"amount": "0.00"}).status_code == 422
    assert set_parts(mum, a).status_code == 422
    ok(set_parts(mum, a, {"note": "x"}))
    assert set_parts(mum, a, {"note": "y"}).status_code == 409


def test_bulk_category_and_filters(family, mum, giro):  # noqa: F811
    c = categories(mum)
    txs = [ok(book(mum, giro, amount), 201) for amount in ("-1.00", "-2.00", "-3.00")]
    split = ok(set_parts(mum, txs[2], {"amount": "-1.00"}, {"amount": "-2.00", "category_id": c["Sport"]["id"]}))
    url = f"{API}/transactions/categorize"
    body = {"ids": [t["id"] for t in txs], "category_id": c["Supermarkt"]["id"]}
    assert ok(mum.client.post(url, json=body)) == {"changed": 2, "skipped": 1}
    # Hauptkategorie schließt Unterkategorien ein; Summe nur über passende Teilbeträge
    page = listing(mum, category=c["Lebensmittel"]["id"])
    assert (page["total"], page["sum_out"]) == (2, "-3.00")
    page = listing(mum, category="none")
    assert ([t["id"] for t in page["items"]], page["sum_out"]) == ([split["id"]], "-1.00")
    assert listing(mum, amount_min="2", amount_max="2.50")["total"] == 1
    assert mum.client.get(f"{API}/transactions?category=quatsch").status_code == 400
    assert ok(mum.client.get(f"{API}/tasks")) == {
        "unassigned": 1, "proposals": 0, "waiting": 0, "templates": 0, "imports": 0}  # fmt: skip
    # fremde Buchung in der Auswahl: nichts wird geändert
    assert family["kind"].client.post(url, json=body).status_code == 404
    assert ok(family["oma"].client.get(f"{API}/tasks"))["unassigned"] == 0


# --------------------------------------------------------------------------------------------- Regeln


def test_rules_assign_imported_and_manual_bookings(mum, giro):  # noqa: F811
    c = categories(mum)
    add_rule(mum, name="Einkauf", counterparty="FRISCHO; supermarkt  beispiel", category_id=c["Supermarkt"]["id"],
             display_name="Supermarkt")  # fmt: skip
    add_rule(mum, name="Später", direction="out", amount_min="0", category_id=c["Sonstiges"]["id"])
    imp = preview(mum, volksbank_csv([("05.01.2026", "SUPERMARKT Beispiel GmbH", "Einkauf", "-42,90"),
                                      ("06.01.2026", "Kiosk", "Zeitung", "-2,00"),
                                      ("07.01.2026", "Muster AG", "Erstattung", "5,00")]))  # fmt: skip
    ok(apply(mum, imp))
    refund, kiosk, shop = listing(mum)["items"]
    part = shop["parts"][0]
    assert (part["category_id"], part["category_source"]) == (c["Supermarkt"]["id"], "rule")
    # erkennbar, welche Regel es war (B-C-06); die erste passende entscheidet
    assert part["rule"]["name"] == "Einkauf" and shop["display_name"] == "Supermarkt"
    assert shop["counterparty_name"] == "SUPERMARKT Beispiel GmbH"
    assert kiosk["parts"][0]["rule"]["name"] == "Später" and refund["parts"][0]["category_id"] is None
    manual = ok(book(mum, giro, counterparty_name="Frischo Musterstadt"), 201)
    assert manual["parts"][0]["category_id"] == c["Supermarkt"]["id"]


@pytest.mark.at("AT-14")
def test_manual_category_is_never_overwritten(mum, giro):  # noqa: F811
    c = categories(mum)
    mine = ok(book(mum, giro, purpose="Holz", category_id=c["Garten"]["id"]), 201)
    other = ok(book(mum, giro, purpose="Holz und Leim"), 201)
    body = rule_body(text="holz", category_id=c["Einrichtung"]["id"])
    test = ok(mum.client.post(f"{API}/rules/preview", json={"rule": body}))
    assert (test["matching"], test["changing"], test["manual"], test["earlier"]) == (2, 1, 1, 0)
    assert len(test["samples"]) == 2 and ok(mum.client.get(f"{API}/rules")) == []
    rule = add_rule(mum, text="holz", category_id=c["Einrichtung"]["id"])
    # Speichern allein ändert vorhandene Buchungen nicht (B-C-05)
    assert reload(mum, other)["parts"][0]["category_id"] is None
    r = mum.client.post(f"{API}/rules/{rule['id']}/apply", json={"version": rule["version"]})
    assert ok(r) == {"changed": 1}
    assert reload(mum, mine)["parts"][0]["category_id"] == c["Garten"]["id"]
    changed = reload(mum, other)
    assert changed["parts"][0]["category_id"] == c["Einrichtung"]["id"]
    # von Hand geändert: danach unangetastet, auch bei erneuter Anwendung
    ok(set_parts(mum, changed, {"id": changed["parts"][0]["id"], "category_id": c["Garten"]["id"]}))
    ok(mum.client.post(f"{API}/rules/{rule['id']}/apply", json={"version": rule["version"]}))
    part = reload(mum, other)["parts"][0]
    assert (part["category_id"], part["category_source"], part["rule"]) == (c["Garten"]["id"], "manual", None)


def test_rule_conditions(db, mum, giro):  # noqa: F811
    from app.models import Rule, Transaction
    from app.services.rules import Matcher

    tx = Transaction(account_id=UUID(giro["id"]), source="manual", booking_date=None, amount=-10,
                     counterparty_name="Stadt  Werk",
                     counterparty_iban=IBAN, creditor_id="DE98ZZZ09999999999", purpose="Strom Januar",
                     booking_text="Lastschrift")  # fmt: skip
    owner = UUID(mum.id)
    for hit, values in (
        (True, {"counterparty": "stadt werk"}),
        (False, {"counterparty": "strom"}),
        (True, {"text": "LASTSCHRIFT"}),
        (True, {"text": "gas; strom"}),
        (True, {"iban": IBAN, "creditor_id": "DE98ZZZ09999999999"}),
        (False, {"iban": OTHER_IBAN}),
        (False, {"creditor_id": "DE00ZZZ00000000000"}),
        (True, {"amount_min": 10, "amount_max": 10}),
        (False, {"amount_min": 11}),
        (False, {"amount_max": 9}),
        (False, {"text": "strom", "direction": "in"}),
        (True, {"text": "strom", "direction": "out", "account_id": UUID(giro["id"])}),
    ):
        rule = Rule(created_by=owner, **values)
        assert (Matcher(db, [rule]).first(tx) is rule) is hit, values


@pytest.mark.parametrize(
    "extra",
    [
        {"text": "x"},
        {"display_name": "x"},
        {"text": " ; ", "display_name": "x"},
        {"direction": "in", "display_name": "x"},
        {"amount_min": "5", "amount_max": "4", "display_name": "x"},
        {"amount_min": "-1", "display_name": "x"},
        {"iban": "DE00", "display_name": "x"},
        {"creditor_id": "quatsch", "display_name": "x"},
        {"name": " ", "text": "x", "display_name": "x"},
    ],
)
def test_incomplete_rules_are_rejected(mum, extra):  # noqa: F811
    assert mum.client.post(f"{API}/rules", json=rule_body(**extra)).status_code == 422


def test_rule_order_can_be_changed(mum, giro):  # noqa: F811
    c = categories(mum)
    first = add_rule(mum, name="A", text="test", category_id=c["Sport"]["id"])
    second = add_rule(mum, name="B", text="test", category_id=c["Kultur"]["id"])
    test = ok(mum.client.post(f"{API}/rules/preview", json={"rule": rule_body(text="test", display_name="x")}))
    assert test["matching"] == 0
    moved = ok(mum.client.post(f"{API}/rules/{second['id']}/move", json={"version": second["version"], "up": True}))
    assert [r["name"] for r in moved] == ["B", "A"]
    tx = ok(book(mum, giro), 201)
    assert tx["parts"][0]["rule"]["name"] == "B"
    test = ok(mum.client.post(f"{API}/rules/preview", json={"rule": rule_body(text="test", display_name="x")}))
    assert (test["matching"], test["earlier"], test["changing"]) == (1, 1, 0)
    # Löschen lässt die Zuordnung bestehen
    b = moved[0]
    assert len(ok(mum.client.delete(f"{API}/rules/{b['id']}?version={b['version']}"))) == 1
    part = reload(mum, tx)["parts"][0]
    assert part["category_id"] == c["Kultur"]["id"] and part["rule"] == {"id": None, "name": None}
    assert first["editable"] and first["own"]


def test_rules_stay_within_the_accounts_of_their_creator(db, family, mum, giro, kid):  # noqa: F811
    c = categories(mum)
    rule = add_rule(kid, name="Kim", text="test", category_id=c["Spielzeug"]["id"])
    # wirkt nur auf dem Konto des Kindes, auch wenn die Mutter bucht
    assert ok(book(mum, giro), 201)["parts"][0]["category_id"] is None
    own = ok(book(mum, kid.account), 201)
    assert own["parts"][0]["category_id"] == c["Spielzeug"]["id"]
    # Regel mit fremdem Konto: nicht möglich und nicht verraten
    r = kid.client.post(f"{API}/rules", json=rule_body(text="x", transfer_account_id=giro["id"]))
    assert r.status_code == 404
    # Eltern pflegen alle Regeln, können sie aber nicht über die Konten des Kindes hinaus ausdehnen
    body = rule_body(text="x", transfer_account_id=giro["id"], version=rule["version"])
    assert mum.client.put(f"{API}/rules/{rule['id']}", json=body).status_code == 400
    # nach Entzug der Freigabe wirkt die Regel nicht mehr
    share(mum, kid.account, kid, "view")
    assert ok(book(mum, kid.account), 201)["parts"][0]["category_id"] is None


@pytest.mark.at("AT-08")
def test_foreign_rules_are_hidden_unless_they_concern_own_accounts(mum, giro, kid):  # noqa: F811
    c = categories(mum)
    add_rule(mum, name="Geschenk für Kim", text="juwelier", category_id=c["Geschenke"]["id"])
    add_rule(mum, name="Taschengeld", iban=OTHER_IBAN, transfer_account_id=kid.account["id"], account_id=giro["id"])
    assert ok(kid.client.get(f"{API}/rules")) == []
    hidden = add_rule(mum, name="Mit Girokonto", account_id=kid.account["id"], text="abc", category_id=c["Sport"]["id"],
                      transfer_account_id=giro["id"])  # fmt: skip
    add_rule(mum, name="Kiosk", text="kiosk", category_id=c["Sport"]["id"])
    tx = ok(book(mum, kid.account, purpose="abc"), 201)
    book(mum, kid.account, purpose="Kiosk")
    seen = ok(kid.client.get(f"{API}/rules"))
    assert [(r["name"], r["editable"]) for r in seen] == [("Kiosk", False)]
    # Regel eines verborgenen Kontos: Zuordnung sichtbar, Name und Umbuchung nicht
    part = reload(kid, tx)["parts"][0]
    assert part["rule"] == {"id": None, "name": None} and part["transfer"] is None
    url = f"{API}/rules/{seen[0]['id']}"
    assert kid.client.post(f"{url}/apply", json={"version": 1}).status_code == 400
    assert kid.client.post(f"{API}/rules/{hidden['id']}/apply", json={"version": 1}).status_code == 404


# --------------------------------------------------------------------------------------------- Umbuchungen


@pytest.mark.at("AT-10")
def test_card_settlement_waits_for_the_later_statement(mum, giro, card):  # noqa: F811
    add_rule(mum, name="Kartenausgleich", counterparty="easybank", transfer_account_id=card["id"], direction="out")
    book(mum, card, "-300.00", "2026-01-03")
    giro_import(mum, giro, ("2026-01-20", "-300.00", "easybank", "Abrechnung", "R1"))
    out = listing(mum, account_id=giro["id"])["items"][0]
    assert (transfer(out)["status"], transfer(out)["source"]) == ("expected", "rule")
    assert [w["account_id"] for w in overview(mum)["waiting"]] == [card["id"]]
    # Die Ausgabe zählt einmal, nicht doppelt
    assert listing(mum)["sum_out"] == "-300.00"
    # Auszug der Karte folgt später mit zwei Tagen Abstand
    imp = preview(mum, volksbank_csv([("22.01.2026", "Zahlung erhalten", "Danke", "300,00")]), card)
    ok(apply(mum, imp, confirm=True))
    out = reload(mum, out)
    assert transfer(out)["status"] == "linked" and overview(mum) == {"proposals": [], "waiting": []}
    page = listing(mum)
    assert (page["sum_in"], page["sum_out"], page["neutral"]) == ("0.00", "-300.00", 2)
    # Rücknahme des Auszugs: die Gegenbuchung wird wieder erwartet, danach erneut verknüpft
    done = ok(mum.client.get(f"{API}/imports/{imp['id']}"))
    back = ok(mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": done["version"]}))
    assert transfer(reload(mum, out))["status"] == "expected"
    ok(apply(mum, back, confirm=True))
    assert transfer(reload(mum, out))["status"] == "linked"


@pytest.mark.at("AT-11")
def test_pocket_money_is_neutral_for_parents_and_income_for_the_child(mum, giro, kid):  # noqa: F811
    imp = preview(mum, volksbank_csv([("10.01.2026", "Kim", "Taschengeld", "-20,00")], ibans=[OTHER_IBAN]))
    ok(apply(mum, imp))
    assert transfer(listing(mum, account_id=giro["id"])["items"][0])["status"] == "expected"
    got = ok(book(kid, kid.account, "20.00", "2026-01-11", purpose="Taschengeld"), 201)
    # Sicht des Kindes: gewöhnliche Buchung, kein Hinweis auf ein anderes Konto (B-U-07)
    assert transfer(got) is None and "Girokonto" not in str(got)
    page = listing(kid)
    assert (page["sum_in"], page["neutral"]) == ("20.00", 0)
    assert listing(kid, transfer="yes")["total"] == 0 and listing(kid, category="none")["total"] == 1
    assert overview(kid) == {"proposals": [], "waiting": []}
    # Gesamtsicht der Eltern: neutral
    page = listing(mum)
    assert (page["sum_in"], page["sum_out"], page["neutral"]) == ("0.00", "0.00", 2)
    assert transfer(reload(mum, got))["account_name"] == "Girokonto" and listing(mum, category="none")["total"] == 0
    transfer_id = transfer(reload(mum, got))["id"]
    assert kid.client.delete(f"{API}/transfers/{transfer_id}").status_code == 404
    # Eigene Kategorie des Kindes ändert die verborgene Umbuchung nicht (B-U-06)
    c = categories(kid)["Taschengeld"]["id"]
    ok(set_parts(kid, got, {"id": got["parts"][0]["id"], "category_id": c}))
    seen = reload(mum, got)["parts"][0]
    assert seen["transfer"]["status"] == "linked" and seen["category_id"] == c


def test_child_can_change_a_booking_with_a_hidden_transfer(mum, giro, kid):  # noqa: F811
    piggy = ok(kid.client.get(f"{API}/accounts"))["accounts"]
    assert len(piggy) == 1
    out = ok(book(mum, giro, "-20.00", transfer={"account_id": kid.account["id"], "create": True}), 201)
    got = listing(kid)["items"][0]
    assert got["purpose"] == "Einzahlung" and transfer(got) is None
    # Aufteilen löst die verborgene Umbuchung ohne jede Meldung
    done = ok(set_parts(kid, got, {"amount": "5.00"}, {"amount": "15.00"}))
    assert [transfer(done, i) for i in (0, 1)] == [None, None]
    assert transfer(reload(mum, out))["status"] == "expected"
    # Löschen durch das Kind: für die Eltern wird die Gegenbuchung wieder erwartet
    assert kid.client.delete(f"{API}/transactions/{got['id']}?version={done['version']}").status_code == 200
    assert transfer(reload(mum, out))["status"] == "expected"


def test_unique_iban_match_links_and_ambiguity_is_only_proposed(mum, giro, savings):  # noqa: F811
    ok(book(mum, savings, "50.00", "2026-01-08"), 201)
    rows = [("10.01.2026", "Sparen", "Rate", "-50,00")]
    ok(apply(mum, preview(mum, volksbank_csv(rows, ibans=[OTHER_IBAN]))))
    out = listing(mum, account_id=giro["id"])["items"][0]
    assert (transfer(out)["status"], transfer(out)["source"]) == ("linked", "auto")
    assert balance(mum, giro)["balance"] == "950.10" and balance(mum, savings)["balance"] == "50.00"
    # zwei mögliche Gegenbuchungen: nur Vorschläge
    ok(book(mum, savings, "70.00", "2026-01-15"), 201)
    ok(book(mum, savings, "70.00", "2026-01-16"), 201)
    rows = [("15.01.2026", "Sparen", "Rate", "-70,00")]
    ok(apply(mum, preview(mum, volksbank_csv(rows, ibans=[OTHER_IBAN]))))
    found = overview(mum)["proposals"]
    assert len(found) == 2 and "IBAN" in found[0]["reason"]
    assert found[0]["into"]["transaction"]["booking_date"] == "2026-01-15"  # die nähere zuerst
    pair = {"part_id": found[0]["out"]["part_id"], "other_part_id": found[0]["into"]["part_id"]}
    assert ok(mum.client.post(f"{API}/transfers/link", json=pair)) == {"proposals": [], "waiting": []}
    assert mum.client.post(f"{API}/transfers/link", json=pair).status_code == 400


def test_rejected_and_dissolved_transfers_do_not_return(mum, giro, savings):  # noqa: F811
    a = ok(book(mum, giro, "-30.00"), 201)
    b = ok(book(mum, savings, "30.00", "2026-01-12"), 201)
    assert transfer(a) is None
    p = overview(mum)["proposals"][0]
    assert p["reason"] == "Nur Betrag und Zeitraum passen"
    pair = {"part_id": p["out"]["part_id"], "other_part_id": p["into"]["part_id"]}
    assert ok(mum.client.post(f"{API}/transfers/reject", json=pair))["proposals"] == []
    # aufgehobene automatische Verknüpfung
    rows = [("20.01.2026", "Sparen", "Rate", "-50,00")]
    ok(book(mum, savings, "50.00", "2026-01-20"), 201)
    ok(apply(mum, preview(mum, volksbank_csv(rows, ibans=[OTHER_IBAN]))))
    out = listing(mum, account_id=giro["id"])["items"][0]
    assert ok(mum.client.delete(f"{API}/transfers/{transfer(out)['id']}")) == {"proposals": [], "waiting": []}
    assert transfer(reload(mum, out)) is None
    # Kategorie ändern löst die Erkennung erneut aus: bleibt aufgehoben
    now = reload(mum, out)
    done = ok(set_parts(mum, now, {"id": now["parts"][0]["id"], "note": "x"}))
    assert transfer(done) is None or transfer(done)["status"] == "expected"
    assert transfer(reload(mum, b)) is None


def test_dissolved_expectation_does_not_return(mum, giro, savings):  # noqa: F811
    rows = [("20.01.2026", "Sparen", "Rate", "-50,00")]
    ok(apply(mum, preview(mum, volksbank_csv(rows, ibans=[OTHER_IBAN]))))
    out = listing(mum)["items"][0]
    done = ok(set_parts(mum, out, {"id": out["parts"][0]["id"]}))  # Umbuchung im Dialog entfernt
    assert transfer(done) is None
    done = ok(set_parts(mum, done, {"id": out["parts"][0]["id"], "note": "x"}))
    assert transfer(done) is None


def test_cash_withdrawal_rule_creates_the_counter_booking_once(mum, giro):  # noqa: F811
    cash = create(mum, "Bargeld", type="bargeld", opening_balance="0.00")
    add_rule(mum, name="Automat", text="geldautomat", transfer_account_id=cash["id"], transfer_create=True)
    rows = [("10.01.2026", "Bank", "Geldautomat Musterstadt", "-50,00")]
    imp = preview(mum, volksbank_csv(rows))
    ok(apply(mum, imp))
    out = listing(mum, account_id=giro["id"])["items"][0]
    assert transfer(out)["status"] == "linked" and transfer(out)["counter_created"]
    assert balance(mum, cash)["balance"] == "50.00"
    counter = listing(mum, account_id=cash["id"])["items"][0]
    # Text der Gegenbuchung nennt das andere Konto nicht
    assert (counter["purpose"], counter["counterparty_name"], counter["source"]) == ("Einzahlung", None, "manual")
    # Ein späterer Auszug desselben Kontos wird zusammengeführt, keine Dublette (B-I-31)
    later = preview(mum, volksbank_csv([("11.01.2026", "Einzahlung", "bar", "50,00")]), cash)
    assert [r["action"] for r in later["rows"]] == ["match"]
    # Rücknahme des Imports nimmt auch die Gegenbuchung mit, erneute Übernahme legt sie einmal an
    done = ok(mum.client.get(f"{API}/imports/{imp['id']}"))
    back = ok(mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": done["version"]}))
    assert listing(mum)["total"] == 0 and balance(mum, cash)["balance"] == "0.00"
    ok(apply(mum, back))
    assert listing(mum)["total"] == 2 and balance(mum, cash)["balance"] == "50.00"


def test_counter_booking_follows_the_original(mum, giro):  # noqa: F811
    cash = create(mum, "Bargeld", type="bargeld", opening_balance="0.00")
    tx = ok(book(mum, giro, "-50.00", transfer={"account_id": cash["id"], "create": True}), 201)
    body = {"booking_date": "2026-01-12", "amount": "-60.00", "purpose": "Automat", "version": tx["version"]}
    tx = ok(mum.client.put(f"{API}/transactions/{tx['id']}", json=body))
    counter = listing(mum, account_id=cash["id"])["items"][0]
    assert (counter["amount"], counter["booking_date"]) == ("60.00", "2026-01-12")
    assert transfer(tx)["status"] == "linked"
    # Gegenbuchung allein gelöscht: wieder erwartet, auf Wunsch neu angelegt
    ok(mum.client.delete(f"{API}/transactions/{counter['id']}?version={counter['version']}"))
    waiting = overview(mum)["waiting"][0]
    assert waiting["can_create"] and waiting["account_id"] == cash["id"]
    url = f"{API}/transfers/{waiting['transfer_id']}/counter"
    assert ok(mum.client.post(url))["waiting"] == []
    assert mum.client.post(url).status_code == 400
    # Richtung umgekehrt: keine Umbuchung mehr, Gegenbuchung verschwindet
    tx = reload(mum, tx)
    ok(mum.client.put(f"{API}/transactions/{tx['id']}", json={**body, "amount": "60.00", "version": tx["version"]}))
    assert listing(mum)["total"] == 1 and transfer(reload(mum, tx)) is None


def test_merging_keeps_the_assignment(mum, giro):  # noqa: F811
    """Zusammenführen mit dem Umsatz der Bank behält Kategorie und Aufteilung (B-I-31), die Rücknahme auch."""
    c = categories(mum)
    tx = ok(book(mum, giro, "-10.00", category_id=c["Sport"]["id"]), 201)
    ok(set_parts(mum, tx, {"amount": "-4.00", "category_id": c["Kultur"]["id"]}, {"amount": "-6.00", "note": "Rest"}))
    add_rule(mum, text="bank", category_id=c["Garten"]["id"])
    imp = preview(mum, volksbank_csv([("11.01.2026", "Bank", "Umsatz", "-10,00")]))
    assert [r["action"] for r in imp["rows"]] == ["match"]
    ok(apply(mum, imp))
    expected = [("-4.00", c["Kultur"]["id"], None), ("-6.00", None, "Rest")]
    assert [(p["amount"], p["category_id"], p["note"]) for p in reload(mum, tx)["parts"]] == expected
    done = ok(mum.client.get(f"{API}/imports/{imp['id']}"))
    ok(mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": done["version"]}))
    assert [(p["amount"], p["category_id"], p["note"]) for p in reload(mum, tx)["parts"]] == expected


def test_large_household_stays_fast(db, owner_engine, mum, giro, savings):  # noqa: F811
    """20.000 Umsätze: Liste, offene Aufgaben, Vorschläge und Regeln bleiben bedienbar."""
    from time import perf_counter

    sql = text(
        "WITH t AS (INSERT INTO transactions (id, account_id, source, booking_date, amount, purpose, version) "
        "SELECT gen_random_uuid(), CASE WHEN i % 2 = 0 THEN CAST(:a AS uuid) ELSE CAST(:b AS uuid) END, 'manual', "
        "DATE '2020-01-02' + i / 10, (CASE WHEN i % 2 = 0 THEN -1 ELSE 1 END) * "
        "((i * 7919) % 30011 + 100) / 100.0, 'Umsatz ' || i, 1 "
        "FROM generate_series(1, 20000) i RETURNING id, amount) "
        "INSERT INTO transaction_parts (id, transaction_id, position, amount) "
        "SELECT gen_random_uuid(), id, 1, amount FROM t"
    )
    db.execute(sql, {"a": giro["id"], "b": savings["id"]})
    db.commit()
    # Statistik wie im Betrieb, dort aktualisiert sie PostgreSQL selbst
    with owner_engine.begin() as conn:
        conn.execute(text("ANALYZE transactions, transaction_parts"))
    c = categories(mum)["Sonstiges"]["id"]
    rule = rule_body(text="umsatz", category_id=c)
    for name, call in {
        "Liste": lambda: listing(mum),
        "Aufgaben": lambda: ok(mum.client.get(f"{API}/tasks")),
        "Umbuchungen": lambda: overview(mum),
        "Regel testen": lambda: ok(mum.client.post(f"{API}/rules/preview", json={"rule": rule})),
        "Kategorien": lambda: categories(mum),
    }.items():
        start = perf_counter()
        call()
        took = perf_counter() - start
        print(f"{name}: {took:.2f} s")
        assert took < 10, name


def test_deleting_an_account_frees_the_other_side(mum, giro, savings):  # noqa: F811
    tx = ok(book(mum, giro, "-50.00", transfer={"account_id": savings["id"], "create": True}), 201)
    r = mum.client.post(f"{API}/accounts/{savings['id']}/archive", json={"version": savings["version"]})
    archived = ok(r)
    assert book(mum, giro, "-1.00", transfer={"account_id": savings["id"]}).status_code == 400
    r = mum.client.delete(f"{API}/accounts/{savings['id']}?version={archived['version']}")
    assert r.status_code == 200, r.text
    assert transfer(reload(mum, tx)) is None and listing(mum)["total"] == 1


@pytest.mark.at("AT-08")
def test_assignment_follows_the_account_access(family, mum, giro, kid):  # noqa: F811
    savings = create(mum, "Sparkonto", type="tagesgeld", opening_balance="0.00")
    share(mum, giro, family["oma"], "view")
    a = ok(book(mum, giro, "-30.00"), 201)
    ok(book(mum, savings, "30.00"), 201)
    p = overview(mum)["proposals"][0]
    pair = {"part_id": p["out"]["part_id"], "other_part_id": p["into"]["part_id"]}
    grandma, admin = family["oma"], family["technik"]
    for call in ("link", "reject"):
        assert kid.client.post(f"{API}/transfers/{call}", json=pair).status_code == 404
        assert grandma.client.post(f"{API}/transfers/{call}", json=pair).status_code == 403
    assert kid.client.get(f"{API}/transactions/{a['id']}").status_code == 404
    assert set_parts(kid, a, {}).status_code == 404 and set_parts(grandma, a, {}).status_code == 403
    r = kid.client.post(f"{API}/transactions", json={"account_id": kid.account["id"], "booking_date": "2026-01-10",
        "amount": "-1.00", "purpose": "x", "transfer": {"account_id": giro["id"]}})  # fmt: skip
    assert r.status_code == 404 and listing(kid)["total"] == 0
    for path in ("categories", "rules", "transfers", "tasks", f"transactions/{a['id']}"):
        assert admin.client.get(f"{API}/{path}").status_code == 403, path
    assert overview(kid)["proposals"] == []


def test_protocol_contains_no_contents(db, mum, giro, savings):  # noqa: F811
    from app.models import AuditEntry

    c = categories(mum)["Sport"]["id"]
    tx = ok(book(mum, giro, "-1234.56", purpose="Geheim", transfer={"account_id": savings["id"], "create": True}), 201)
    add_rule(mum, name="Regelname", text="Geheim", category_id=c)
    ok(set_parts(mum, reload(mum, tx), {"category_id": c, "note": "Notiz"}))
    entries = [e for e in db.scalars(select(AuditEntry))]
    assert {"rule.created", "transaction.assigned"} <= {e.action for e in entries}
    dump = " ".join(str(e.details) for e in entries)
    for word in ("1234", "Geheim", "Regelname", "Notiz", "Sparkonto", OTHER_IBAN):
        assert word not in dump


def test_transfer_window_is_configurable(db, mum, giro, savings):  # noqa: F811
    from tests.conftest import set_settings

    book(mum, giro, "-30.00", "2026-01-01")
    book(mum, savings, "30.00", "2026-01-09")
    assert overview(mum)["proposals"] == []
    set_settings(db, transfer_days=10)
    assert len(overview(mum)["proposals"]) == 1


def test_locked_person_rules_have_no_effect(db, client_factory, family, mum, giro):  # noqa: F811
    from app.models import User

    c = categories(mum)["Sport"]["id"]
    make_user(db, "tante.test", roles=["eltern"])
    aunt = login(client_factory(), "tante.test")
    add_rule(aunt, text="test", category_id=c)
    assert ok(book(mum, giro), 201)["parts"][0]["category_id"] == c
    db.expire_all()
    db.scalars(select(User).where(User.username == "tante.test")).one().is_active = False
    db.commit()
    assert ok(book(mum, giro), 201)["parts"][0]["category_id"] is None
