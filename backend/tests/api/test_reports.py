"""Auswertungen, Budgets, Prognose, Export und Hinweise (B-A-01 bis B-A-07, B-N-02, AT-08, AT-11). Frei erfunden."""

import io
from datetime import date
from decimal import Decimal

import pytest
from pdfminer.high_level import extract_pages, extract_text
from sqlalchemy import select, update

from app.models import AccountAlert, Notification, Transaction
from app.services import alerts
from tests.api.test_accounts import API, create, family, share  # noqa: F401
from tests.api.test_assignment import add_rule, card, categories, giro_import, kid, savings, set_parts  # noqa: F401
from tests.api.test_transactions import book, giro, listing, mum, scanner  # noqa: F401

TODAY = date(2026, 7, 15)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    for module in ("reports", "forecast", "alerts"):
        monkeypatch.setattr(f"app.services.{module}.berlin_today", lambda: TODAY)


def ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json() if r.content else None


def report(session, kind, start="2026-01-01", end="2026-12-31", accounts=(), **extra):
    params = {"date_from": start, "date_to": end, "account_id": [a["id"] for a in accounts], **extra}
    return ok(session.client.get(f"{API}/reports/{kind}", params=params))


def add(session, account, amount, day, **extra):
    return ok(book(session, account, amount, day, **extra), 201)


def names(r):
    return [a["name"] for a in r["accounts"]]


# --------------------------------------------------------------------------------------------- Einnahmen und Ausgaben


def test_cashflow_by_month_and_year_with_comparison(mum, giro):  # noqa: F811
    for amount, day in (("2000.00", "2026-05-31"), ("-300.10", "2026-05-02"), ("-50.05", "2026-06-30"),
                        ("-20.00", "2026-07-01"), ("-7.00", "2025-12-31")):  # fmt: skip
        add(mum, giro, amount, day)
    r = report(mum, "cashflow")
    assert r["unit"] == "month" and len(r["periods"]) == 12 and names(r) == ["Girokonto"]
    assert (r["periods"][4]["income"], r["periods"][4]["expense"]) == ("2000.00", "-300.10")
    assert (r["total"]["income"], r["total"]["expense"], r["total"]["balance"]) == ("2000.00", "-370.15", "1629.85")
    assert r["unassigned"] == 4
    # Laufendes Jahr: verglichen wird bis zum selben Tag des Vorjahres, der 31.12.2025 gehört nicht dazu
    c = r["comparison"]
    assert (c["previous"]["date_from"], c["previous"]["date_to"]) == ("2025-01-01", "2025-07-15")
    assert c["previous"]["expense"] == "0.00" and c["incomplete"] == [giro["id"]]
    years = report(mum, "cashflow", "2025-01-01", unit="year")
    assert [p["expense"] for p in years["periods"]] == ["-7.00", "-370.15"]
    june = report(mum, "cashflow", "2026-06-01", "2026-06-30")["comparison"]
    assert (june["current"]["expense"], june["previous"]["expense"]) == ("-50.05", "-300.10")


@pytest.mark.at("AT-11")
def test_transfers_count_only_if_one_account_is_outside(mum, giro, savings):  # noqa: F811
    tx = add(mum, giro, "-200.00", "2026-06-05", transfer={"account_id": savings["id"], "create": True})
    add(mum, giro, "-10.00", "2026-06-06")
    both = report(mum, "cashflow")["total"]
    assert (both["income"], both["expense"]) == ("0.00", "-10.00")
    alone = report(mum, "cashflow", accounts=[giro])["total"]
    assert (alone["income"], alone["expense"]) == ("0.00", "-210.00")
    assert report(mum, "cashflow", accounts=[savings])["total"]["income"] == "200.00"
    # Ohne Kategorie steht sie als Umbuchung da, nicht als „nicht zugeordnet“
    rows = {x["key"]: x["amount"] for x in report(mum, "categories", accounts=[giro])["rows"]}
    assert rows == {"transfer": "-200.00", "none": "-10.00"}
    page = listing(mum, account_id=giro["id"], category="transfer", direction="out")
    assert page["total"] == 1 and page["sum_out"] == "-200.00" and page["items"][0]["id"] == tx["id"]
    # Mit Kategorie zählt sie dort, aber nur in der Auswahl eines Kontos
    saving = categories(mum)["Lebensmittel"]["id"]
    part = {"category_id": saving, "transfer": {"account_id": savings["id"]}}
    ok(set_parts(mum, tx, {"id": tx["parts"][0]["id"], **part}))
    assert {x["key"] for x in report(mum, "categories", accounts=[giro])["rows"]} == {saving, "none"}
    assert {x["key"] for x in report(mum, "categories")["rows"]} == {"none"}


def test_every_category_row_matches_the_filtered_list(mum, giro, card):  # noqa: F811
    c = categories(mum)
    food, shop = c["Lebensmittel"]["id"], c["Supermarkt"]["id"]
    add(mum, giro, "-40.00", "2026-06-01", category_id=shop)
    add(mum, card, "-15.50", "2026-06-02", category_id=shop)
    add(mum, giro, "5.00", "2026-06-03", category_id=shop)  # Erstattung
    add(mum, giro, "-3.00", "2026-06-04", category_id=food)
    split = add(mum, giro, "-30.00", "2026-06-05")
    ok(set_parts(mum, split, {"amount": "-20.00", "category_id": shop}, {"amount": "-10.00"}))
    add(mum, giro, "-9.00", "2026-05-20", category_id=shop)
    period = ("2026-06-01", "2026-06-30")
    r = report(mum, "categories", *period)
    main = next(x for x in r["rows"] if x["key"] == food)
    assert (main["amount"], main["opposite"], main["previous"]) == ("-78.50", "5.00", "-9.00")
    assert [(k["key"], k["amount"], k["exact"]) for k in main["children"]] == [
        (shop, "-75.50", False), (food, "-3.00", True),
    ]  # fmt: skip
    assert r["rows"][-1]["key"] == "none" and r["total"] == "-88.50"
    assert r["total"] == report(mum, "cashflow", *period)["total"]["expense"]
    for row in [*r["rows"], *main["children"]]:
        page = listing(
            mum, date_from=period[0], date_to=period[1], direction="out", category=row["key"],
            exact=row["exact"], account_id=[giro["id"], card["id"]], pending=False,
        )  # fmt: skip
        assert (page["sum_out"], page["total"]) == (row["amount"], row["transactions"]), row


def test_default_selection_follows_the_total(mum, giro, db):  # noqa: F811
    create(mum, "Depot", include_in_total=False)
    old = create(mum, "Altes Konto")
    add(mum, old, "-5.00", "2026-02-01")
    ok(mum.client.post(f"{API}/accounts/{old['id']}/archive", json={"version": old["version"]}))
    # Archivierte zählen in vergangenen Ausgaben, nicht im Gesamtsaldo
    assert names(report(mum, "cashflow")) == ["Altes Konto", "Girokonto"]
    assert names(report(mum, "wealth")) == ["Girokonto"]


@pytest.mark.parametrize(
    ("start", "end"), [("2026-02-01", "2026-01-01"), ("1900-01-01", "2026-01-01"), ("2026-01-01", "2199-01-01")]
)
def test_invalid_periods_are_rejected(mum, giro, start, end):  # noqa: F811
    for kind in ("cashflow", "categories", "wealth"):
        r = mum.client.get(f"{API}/reports/{kind}", params={"date_from": start, "date_to": end})
        assert r.status_code == 400, r.text


# --------------------------------------------------------------------------------------------- Vermögensverlauf


def test_wealth_matches_the_account_list_and_shows_gaps(mum, giro, savings):  # noqa: F811
    # giro: Anfangssaldo 1000,10 am 01.01.2026
    add(mum, giro, "-100.00", "2025-12-15")  # im Anfangssaldo enthalten
    add(mum, giro, "-0.10", "2026-03-10")
    add(mum, giro, "500.00", "2026-07-02")
    add(mum, savings, "50.00", "2026-04-01")
    r = report(mum, "wealth", "2025-10-01", "2026-12-31")
    assert r["unit"] == "month" and r["date_to"] == "2026-07-15" and r["points"][-1]["day"] == "2026-07-15"
    by_day = {p["day"]: p for p in r["points"]}
    series = {s["account_id"]: dict(zip(by_day, s["values"], strict=True)) for s in r["series"]}
    assert series[giro["id"]]["2025-11-30"] is None and by_day["2025-11-30"]["total"] is None
    assert series[giro["id"]]["2025-12-31"] == "1000.10"
    # Das Sparkonto beginnt erst am 01.01.: Der Gesamtsaldo davor ist unvollständig
    assert by_day["2025-12-31"]["uncertain"] == [savings["id"]]
    assert series[giro["id"]]["2026-03-31"] == "1000.00" and by_day["2026-03-31"]["uncertain"] == []
    accounts = ok(mum.client.get(f"{API}/accounts"))
    assert by_day["2026-07-15"]["total"] == accounts["total"] == "1550.00"
    daily = report(mum, "wealth", "2025-12-10", "2026-01-10", accounts=[giro])
    assert daily["unit"] == "day" and len(daily["points"]) == 32
    values = {p["day"]: p["total"] for p in daily["points"]}
    assert (values["2025-12-14"], values["2025-12-15"], values["2026-01-10"]) == (None, "1000.10", "1000.10")


def test_wealth_marks_time_after_the_last_statement(mum, giro):  # noqa: F811
    giro_import(mum, giro, ("2026-04-20", "-10.00", "Muster GmbH", "Test", "R1"))
    r = report(mum, "wealth", "2026-01-01", "2026-12-31")
    flagged = [p["day"] for p in r["points"] if p["uncertain"]]
    assert flagged == ["2026-05-31", "2026-06-30", "2026-07-15"]


# --------------------------------------------------------------------------------------------- Sicht des Kindes


@pytest.mark.at("AT-08")
def test_child_reports_and_exports_do_not_reveal_other_accounts(mum, giro, kid, family):  # noqa: F811
    add(mum, giro, "-30.00", "2026-06-01", purpose="Taschengeld", transfer={
        "account_id": kid.account["id"], "create": True})  # fmt: skip
    add(mum, giro, "-999.00", "2026-06-02", purpose="Geheime Ausgabe")
    period = {"date_from": "2026-06-01", "date_to": "2026-06-30"}
    r = report(kid, "cashflow", *period.values())
    assert names(r) == ["Taschengeldkonto"] and r["total"]["income"] == "30.00" and r["unassigned"] == 1
    assert [x["key"] for x in report(kid, "categories", *period.values(), direction="in")["rows"]] == ["none"]
    assert report(kid, "wealth", *period.values())["points"][-1]["total"] == "30.00"
    for path in (
        "transactions/export", "reports/cashflow/export", "reports/categories/export", "reports/wealth/export",
    ):  # fmt: skip
        for kind in ("csv",) if path.startswith("trans") else ("csv", "pdf"):
            res = kid.client.get(f"{API}/{path}", params={**period, "format": kind, "direction": "in"})
            assert res.status_code == 200, res.text
            text = extract_text(io.BytesIO(res.content)) if kind == "pdf" else res.content.decode("utf-8-sig")
            assert "30,00" in text and "Taschengeldkonto" in text
            assert "Girokonto" not in text and "Geheim" not in text and "999" not in text, path
            assert "Umbuchung mit nicht" not in text
    # Fremde Konten sind nicht wählbar und nicht erkennbar
    for path in ("reports/cashflow", "reports/categories", "reports/wealth", "transactions", "transactions/export"):
        assert kid.client.get(f"{API}/{path}", params={**period, "account_id": giro["id"]}).status_code == 404, path
    assert kid.client.get(f"{API}/forecast", params={"account_id": giro["id"]}).status_code == 404
    assert kid.client.get(f"{API}/accounts/{giro['id']}/alert").status_code == 404
    assert kid.client.put(f"{API}/accounts/{giro['id']}/alert", json={"balance_below": "1"}).status_code == 404
    admin = family["technik"].client
    assert admin.get(f"{API}/reports/cashflow", params=period).status_code == 403
    assert admin.get(f"{API}/budgets", params={"month": "2026-06-01"}).status_code == 403


# --------------------------------------------------------------------------------------------- Export


def test_transaction_export_has_one_line_per_part_and_no_formulas(mum, giro):  # noqa: F811
    c = categories(mum)
    tx = add(mum, giro, "-30.00", "2026-06-05", counterparty_name='=HYPERLINK("x")', purpose="Einkauf; groß")
    ok(set_parts(mum, tx, {"amount": "-20.00", "category_id": c["Supermarkt"]["id"], "note": "Käse"},
                 {"amount": "-10.00"}))  # fmt: skip
    add(mum, giro, "-1.00", "2026-05-01")
    res = mum.client.get(f"{API}/transactions/export", params={"date_from": "2026-06-01"})
    assert res.headers["content-type"].startswith("text/csv") and "attachment" in res.headers["content-disposition"]
    assert res.content.startswith(b"\xef\xbb\xbf")
    head, *lines = res.content.decode("utf-8-sig").splitlines()
    assert head.startswith("Buchungstag;Wertstellung;Konto;Name;Gegenseite") and len(lines) == 2
    assert '"\'=HYPERLINK(""x"")"' in lines[0] and '"Einkauf; groß"' in lines[0]
    assert "-20,00;Lebensmittel;Supermarkt;;Käse;;gebucht" in lines[0] and "-10,00;;;;;;gebucht" in lines[1]


def test_large_export_is_complete(mum, giro, db):  # noqa: F811
    from uuid import UUID

    db.add_all(
        Transaction(account_id=UUID(giro["id"]), source="manual", booking_date=date(2026, 1, 1 + n % 28),
                    amount=Decimal(-n - 1), purpose=f"Nr {n}") for n in range(1203)
    )  # fmt: skip
    db.commit()
    lines = mum.client.get(f"{API}/transactions/export").content.decode("utf-8-sig").splitlines()[1:]
    assert len(lines) == len(set(lines)) == 1203


def test_pdf_has_logo_household_and_accounts(mum, giro, family):  # noqa: F811
    add(mum, giro, "-30.00", "2026-06-05", category_id=categories(mum)["Supermarkt"]["id"])
    for n in range(24):
        add(mum, giro, "-1.00", f"{2024 + n // 12}-{n % 12 + 1:02}-01")
    odd = create(mum, "Şükrü <b>& Łukasz</b>")
    for kind, title in (("cashflow", "Einnahmen und Ausgaben"), ("categories", "Ausgaben nach Kategorien"),
                        ("wealth", "Vermögensverlauf")):  # fmt: skip
        params = {"date_from": "2024-01-01", "date_to": "2026-07-31", "format": "pdf"}
        res = mum.client.get(f"{API}/reports/{kind}/export", params=params)
        assert res.status_code == 200 and res.content.startswith(b"%PDF"), res.text[:300]
        text = extract_text(io.BytesIO(res.content))
        assert title in text and "Mein Haushalt" in text and "VAMIREO.banking" in text and "Seite 1 von" in text
        assert "Girokonto" in text and odd["name"] in text and "Einbezogen (2 Konten)" in text
        page = next(iter(extract_pages(io.BytesIO(res.content))))
        assert any(type(o).__name__ in ("LTFigure", "LTImage") for o in page), "Logo fehlt"


# --------------------------------------------------------------------------------------------- Budgets


def put_budget(session, category, amount, month="2026-06-01", expected=None):
    body = {"category_id": category["id"], "month": month, "amount": amount, "expected": expected}
    return session.client.put(f"{API}/budgets", json=body)


def budgets(session, month="2026-06-01"):
    return ok(session.client.get(f"{API}/budgets", params={"month": month}))


def test_household_budgets_are_shared_and_keep_their_history(mum, giro, family):  # noqa: F811
    c = categories(mum)
    food, shop = c["Lebensmittel"], c["Supermarkt"]
    add(mum, giro, "-80.00", "2026-06-10", category_id=shop["id"])
    add(mum, giro, "10.00", "2026-06-11", category_id=shop["id"])
    r = ok(put_budget(mum, food, "60.00"))
    item = r["items"][0]
    assert (item["spent"], item["remaining"], item["exceeded"], r["household"]) == ("70.00", "-10.00", True, True)
    ok(put_budget(family["vater"], shop, "100.00"))
    r = budgets(mum)
    assert len(r["items"]) == 2 and (r["total"], r["total_spent"]) == ("60.00", "70.00")  # nicht doppelt
    # Ab August mehr; frühere Monate bleiben. Ein veralteter Stand überschreibt nichts
    ok(put_budget(mum, food, "90.00", "2026-08-01", expected="60.00"))
    assert put_budget(family["vater"], food, "70.00", "2026-08-01", expected="60.00").status_code == 409
    amounts = {m: {i["category_id"]: i["amount"] for i in budgets(mum, m)["items"]}.get(food["id"])
               for m in ("2026-05-01", "2026-07-01", "2026-08-01")}  # fmt: skip
    assert amounts == {"2026-05-01": None, "2026-07-01": "60.00", "2026-08-01": "90.00"}
    ok(put_budget(mum, food, None, "2026-09-01", expected="90.00"))
    assert [i["category_id"] for i in budgets(mum, "2026-09-01")["items"]] == [shop["id"]]
    assert put_budget(mum, c["Gehalt"] if "Gehalt" in c else next(x for x in c.values() if x["direction"] == "in"),
                      "5.00").status_code == 400  # fmt: skip
    assert put_budget(mum, food, "0").status_code == 422


def test_child_budgets_are_private(mum, giro, kid, family):  # noqa: F811
    toys = categories(mum)["Supermarkt"]
    ok(put_budget(mum, toys, "500.00"))
    add(kid, kid.account, "-4.00", "2026-06-10", category_id=toys["id"])
    assert budgets(kid)["items"] == []
    r = ok(put_budget(kid, toys, "3.00"))
    assert r["household"] is False and r["items"][0]["spent"] == "4.00" and names(r) == ["Taschengeldkonto"]
    assert [i["amount"] for i in budgets(mum)["items"]] == ["500.00"]
    assert put_budget(family["oma"], toys, "3.00").status_code == 403


def test_merging_categories_keeps_budgets(mum, giro):  # noqa: F811
    c = categories(mum)
    a, b = c["Supermarkt"], c["Lebensmittel"]
    ok(put_budget(mum, a, "40.00"))
    body = {"name": "Hofladen", "parent_id": b["id"], "direction": "out", "color": "gruen", "icon": "cart"}
    other = ok(mum.client.post(f"{API}/categories", json=body), 201)
    target = next(x for x in other["categories"] if x["name"] == "Hofladen")
    ok(mum.client.post(f"{API}/categories/{a['id']}/merge", json={"version": a["version"], "target_id": target["id"]}))
    assert [(i["category_id"], i["amount"]) for i in budgets(mum)["items"]] == [(target["id"], "40.00")]


def test_budget_export(mum, giro):  # noqa: F811
    ok(put_budget(mum, categories(mum)["Supermarkt"], "40.00"))
    for kind in ("csv", "pdf"):
        res = mum.client.get(f"{API}/budgets/export", params={"month": "2026-06-01", "format": kind})
        text = extract_text(io.BytesIO(res.content)) if kind == "pdf" else res.content.decode("utf-8-sig")
        assert "Supermarkt" in text and "40,00" in text and "Juni 2026" in text


# --------------------------------------------------------------------------------------------- Prognose


def get_forecast(session, **params):
    return ok(session.client.get(f"{API}/forecast", params=params))


def test_forecast_from_recurring_payments(mum, giro, savings):  # noqa: F811
    for m in range(2, 8):
        add(mum, giro, "-850.00", f"2026-{m:02}-01", counterparty_name="Hausverwaltung Beispiel")
        add(mum, giro, "2500.00", f"2026-{m - 1:02}-28", counterparty_name="Muster AG")
        add(mum, giro, "-100.00", f"2026-{m:02}-05", counterparty_name="Sparen", transfer={
            "account_id": savings["id"], "create": True})  # fmt: skip
    r = get_forecast(mum, weeks=4)
    start = ok(mum.client.get(f"{API}/accounts"))["total"]
    assert r["start"] == start
    assert [(e["day"], e["amount"], e["neutral"]) for e in r["events"]] == [
        ("2026-07-28", "2500.00", False), ("2026-08-01", "-850.00", False), ("2026-08-05", "-100.00", True),
    ]  # fmt: skip
    # Die Umbuchung verändert die Konten, nicht die Summe
    assert Decimal(r["end"]) == Decimal(start) + 1650
    ends = {a["account_id"]: Decimal(a["end"]) - Decimal(a["balance"]) for a in r["by_account"]}
    assert ends == {giro["id"]: 1550, savings["id"]: 100}
    rent = next(x for x in r["recurring"] if x["name"] == "Hausverwaltung Beispiel")
    assert rent["interval"] == "monthly" and rent["count"] == 6
    body = {"key": rent["key"], "hidden": True}
    ok(mum.client.put(f"{API}/forecast/hidden", json=body), 204)
    hidden = get_forecast(mum, weeks=4)
    assert Decimal(hidden["end"]) == Decimal(start) + 2500
    assert next(x for x in hidden["recurring"] if x["key"] == rent["key"])["hidden"] is True
    ok(mum.client.put(f"{API}/forecast/hidden", json={**body, "hidden": False}), 204)
    assert get_forecast(mum, weeks=4)["end"] == r["end"]


# --------------------------------------------------------------------------------------------- Hinweise


def notes(db, person, kind=None):
    stmt = select(Notification).where(Notification.user_id == person.id)
    return [n for n in db.scalars(stmt) if kind is None or n.type == kind]


def check(db):
    assert alerts.check_all(db) == 0
    db.expire_all()


def test_low_balance_is_reported_once_until_it_recovers(mum, giro, db, family):  # noqa: F811
    ok(mum.client.put(f"{API}/accounts/{giro['id']}/alert", json={"balance_below": "500.00"}))
    check(db)
    assert notes(db, mum) == []
    tx = add(mum, giro, "-600.00", "2026-07-01")
    check(db)
    check(db)
    (n,) = notes(db, mum, "balance_low")
    assert n.link == f"/konten/{giro['id']}" and "600" not in n.text and "Girokonto" not in n.text
    assert notes(db, family["vater"]) == []  # persönliche Einstellung
    ok(mum.client.delete(f"{API}/transactions/{tx['id']}?version={tx['version']}"))
    check(db)
    assert db.scalar(select(AccountAlert)).balance_reported is False
    db.execute(update(Notification).values(dedup_key="früher"))
    db.commit()
    add(mum, giro, "-600.00", "2026-07-02")
    check(db)
    assert len(notes(db, mum, "balance_low")) == 2
    r = ok(mum.client.put(f"{API}/accounts/{giro['id']}/alert", json={}))
    assert r == {"balance_below": None, "statement_days": None} and db.scalar(select(AccountAlert)) is None


def test_alerts_end_with_the_access(mum, kid, db):  # noqa: F811
    ok(kid.client.put(f"{API}/accounts/{kid.account['id']}/alert", json={"balance_below": "500.00"}))
    assert share(mum, kid.account, kid, None).status_code in (200, 204)
    check(db)
    assert notes(db, kid) == []


def test_large_debit_reports_only_new_bank_bookings(mum, giro, savings, db):  # noqa: F811
    def pref(**body):
        return mum.client.put(f"{API}/notifications/preferences/large_debit", json={"email": False, **body})

    giro_import(mum, giro, ("2026-07-10", "-900.00", "Vorher GmbH", "alt", "R0"))
    ok(pref(amount="300.00"), 204)
    check(db)
    assert notes(db, mum) == []
    add_rule(mum, counterparty="Eigenes Konto", transfer_account_id=savings["id"])
    giro_import(
        mum, giro,
        ("2026-07-12", "-299.99", "Klein GmbH", "darunter", "R1"),
        ("2026-07-12", "-300.00", "Gross GmbH", "erreicht", "R2"),
        ("2026-05-12", "-700.00", "Alt GmbH", "zu alt", "R3"),
        ("2026-07-12", "-800.00", "Eigenes Konto", "Umbuchung", "R4"),
    )  # fmt: skip
    add(mum, savings, "-5000.00", "2026-07-12")  # selbst erfasst
    check(db)
    check(db)
    assert len(notes(db, mum, "large_debit")) == 1
    ok(pref(amount="300.00", enabled=False), 204)
    assert pref(amount="0").status_code == 422
    r = mum.client.put(f"{API}/notifications/preferences/bank_failed", json={"email": True, "enabled": False})
    assert r.status_code == 400


def test_overdue_statement_and_exceeded_budget(mum, giro, db, family):  # noqa: F811
    ok(mum.client.put(f"{API}/accounts/{giro['id']}/alert", json={"statement_days": 35}))
    giro_import(mum, giro, ("2026-06-20", "-10.00", "Muster GmbH", "Test", "R1"))
    food = categories(mum)["Lebensmittel"]
    ok(put_budget(mum, food, "20.00", "2026-07-01"))
    check(db)
    assert notes(db, mum) == []
    db.execute(update(AccountAlert).values(statement_days=20))
    db.commit()
    add(mum, giro, "-20.01", "2026-07-03", category_id=food["id"])
    check(db)
    check(db)
    assert sorted(n.type for n in notes(db, mum)) == ["budget_exceeded", "statement_overdue"]
    assert [n.type for n in notes(db, family["vater"])] == ["budget_exceeded"]
    assert notes(db, family["technik"]) == notes(db, family["oma"]) == []
    ok(family["vater"].client.put(f"{API}/notifications/preferences/budget_exceeded", json={
        "email": False, "enabled": False}), 204)  # fmt: skip


def test_preferences_offer_only_what_can_happen(family):  # noqa: F811
    types = {
        n: [p["type"] for p in ok(family[n].client.get(f"{API}/notifications/preferences"))] for n in family
    }  # fmt: skip
    assert "bank_failed" in types["mutter"] and "large_debit" in types["mutter"]
    assert types["kind"] == ["balance_low", "large_debit", "budget_exceeded", "statement_overdue",
                             "import_review", "import_failed", "template_due", "template_failed"]  # fmt: skip
    assert types["technik"] == []
