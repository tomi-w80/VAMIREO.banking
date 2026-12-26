"""Buchungen und Dateiimport (B-I-01 bis B-I-32, AT-07, AT-08, AT-13). Alle Angaben sind frei erfunden."""

import pytest
from sqlalchemy import select

from tests.api.test_accounts import API, OTHER_IBAN, account_body, create, family, names, share  # noqa: F401
from tests.conftest import EICAR, clamav_available
from tests.statements import (
    EASYBANK_ROWS,
    IBAN,
    MT940,
    PDF_HEAD,
    PDF_ROWS,
    camt053,
    easybank_pdf,
    easybank_xlsx,
    volksbank_csv,
)

ROWS = [("05.01.2026", "Supermarkt Beispiel", "Einkauf", "-42,90"), ("15.01.2026", "Muster AG", "Erstattung", "100,00")]


@pytest.fixture(autouse=True)
def scanner(monkeypatch, request):  # noqa: ANN001, ANN201
    """Virenscanner als „sauber“ annehmen; die Prüfung selbst testen die Tests mit der Marke ``real_scanner``."""
    if "real_scanner" not in request.keywords:
        from app.services import clamav

        monkeypatch.setattr(clamav, "scan", lambda data: clamav.ScanResult(True))


@pytest.fixture
def mum(family):  # noqa: ANN001, ANN201, F811
    return family["mutter"]


@pytest.fixture
def giro(mum):  # noqa: ANN001, ANN201
    return create(mum, "Girokonto", iban=IBAN)


def upload(session, data, account=None, name="umsaetze.csv"):  # noqa: ANN001, ANN201
    form = {"account_id": account["id"]} if account else {}
    return session.client.post(f"{API}/imports", files={"file": (name, data)}, data=form)


def preview(session, data, account=None):  # noqa: ANN001, ANN201
    r = upload(session, data, account)
    assert r.status_code == 201, r.text
    return r.json()


def apply(session, imp, confirm=False):  # noqa: ANN001, ANN201
    return session.client.post(f"{API}/imports/{imp['id']}/apply", json={"version": imp["version"], "confirm": confirm})


def book(session, account, amount="-10.00", day="2026-01-10", **extra):  # noqa: ANN001, ANN201
    body = {"account_id": account["id"], "booking_date": day, "amount": amount, "purpose": "Test", **extra}
    return session.client.post(f"{API}/transactions", json=body)


def listing(session, **params):  # noqa: ANN001, ANN201
    r = session.client.get(f"{API}/transactions", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def balance(session, account):  # noqa: ANN001, ANN201
    return session.client.get(f"{API}/accounts/{account['id']}").json()


def actions(imp):  # noqa: ANN001, ANN201
    return [r["action"] for r in imp["rows"]]


# --------------------------------------------------------------------------------------------- Buchungen


def test_manual_bookings_change_the_balance(mum, giro):
    r = book(mum, giro, "-12.34", counterparty_name="Bäckerei  Beispiel", note="Brot")
    assert r.status_code == 201, r.text
    tx = r.json()
    assert tx["counterparty_name"] == "Bäckerei Beispiel"
    acc = balance(mum, giro)
    assert (acc["balance"], acc["balance_source"], acc["balance_date"]) == ("987.76", "computed", "2026-01-10")
    body = {"booking_date": "2026-01-11", "amount": "-12.00", "purpose": "Brot", "version": tx["version"]}
    changed = mum.client.put(f"{API}/transactions/{tx['id']}", json=body).json()
    assert changed["amount"] == "-12.00" and changed["counterparty_name"] is None
    # veraltete Ansicht überschreibt nichts
    assert mum.client.put(f"{API}/transactions/{tx['id']}", json=body).status_code == 409
    assert mum.client.delete(f"{API}/transactions/{tx['id']}?version={changed['version']}").status_code == 200
    acc = balance(mum, giro)
    assert (acc["balance"], acc["balance_source"], acc["transactions"]) == ("1000.10", "opening", 0)


@pytest.mark.parametrize(
    "extra",
    [{"amount": "0"}, {"amount": 1.5}, {"amount": "1.234"}, {"day": "2999-01-01"}, {"purpose": " "}],
)  # fmt: skip
def test_invalid_bookings_are_rejected(mum, giro, extra):
    r = book(mum, giro, **extra)
    assert r.status_code in (400, 422), r.text
    assert listing(mum)["total"] == 0


@pytest.mark.at("AT-08")
def test_bookings_and_imports_follow_the_account_access(family, giro):  # noqa: F811
    mum, kid, grandma = family["mutter"], family["kind"], family["oma"]
    tx = book(mum, giro).json()
    imp = preview(mum, volksbank_csv(ROWS))
    row = imp["rows"][0]["id"]
    v = {"version": 1}
    calls = [
        ("GET", f"/transactions?account_id={giro['id']}", None),
        ("GET", f"/accounts/{giro['id']}/suggestions", None),
        ("PUT", f"/transactions/{tx['id']}", {"booking_date": "2026-01-11", "amount": "1.00", "purpose": "x", **v}),
        ("PUT", f"/transactions/{tx['id']}/own", {"note": "x", **v}),
        ("DELETE", f"/transactions/{tx['id']}?version=1", None),
        ("GET", f"/imports/{imp['id']}", None),
        ("GET", f"/imports/{imp['id']}/file", None),
        ("PUT", f"/imports/{imp['id']}/mapping", {"mapping": {}, **v}),
        ("PUT", f"/imports/{imp['id']}/rows/{row}", {"decision": "skip", **v}),
        ("POST", f"/imports/{imp['id']}/apply", v),
        ("POST", f"/imports/{imp['id']}/revert", v),
        ("DELETE", f"/imports/{imp['id']}?version=1", None),
    ]
    for method, path, body in calls:
        r = kid.client.request(method, API + path, json=body)
        assert r.status_code == 404, (method, path, r.text)
        assert family["technik"].client.request(method, API + path, json=body).status_code == 403
    assert book(kid, giro).status_code == 404
    assert upload(kid, volksbank_csv(ROWS), giro).status_code == 404
    # Die IBAN eines fremden Kontos führt zur selben Meldung wie eine unbekannte
    own = upload(kid, volksbank_csv(ROWS))
    other = upload(kid, volksbank_csv(ROWS, iban=OTHER_IBAN))
    assert own.status_code == other.status_code == 400 and own.json() == other.json()
    assert listing(kid)["total"] == 0 and kid.client.get(f"{API}/imports").json() == []
    # Sehen: lesen ja, ändern nein
    for person in (kid, grandma):
        assert share(mum, giro, person, "view").status_code == 200
        assert listing(person)["total"] == 1
        assert person.client.get(f"{API}/imports/{imp['id']}").status_code == 200
        assert book(person, giro).status_code == 403
        assert upload(person, volksbank_csv(ROWS), giro).status_code == 403
        assert person.client.delete(f"{API}/transactions/{tx['id']}?version=1").status_code == 403
        assert apply(person, imp).status_code == 403
    # Bearbeiten: Kind bucht selbst (OE-05)
    assert share(mum, giro, kid, "edit").status_code == 200
    assert book(kid, giro).status_code == 201


def test_search_and_filters(mum, giro):
    other = create(mum, "Bargeld", type="bargeld")
    book(mum, giro, "-12.50", "2026-01-05", counterparty_name="Café 100%", purpose="Kuchen")
    book(mum, giro, "2000.00", "2026-01-31", counterparty_name="Muster AG", purpose="Gehalt")
    book(mum, other, "-3.00", "2026-02-01", purpose="Eis")
    assert listing(mum)["total"] == 3
    page = listing(mum, account_id=giro["id"])
    assert (page["total"], page["sum_in"], page["sum_out"]) == (2, "2000.00", "-12.50")
    assert [t["booking_date"] for t in page["items"]] == ["2026-01-31", "2026-01-05"]
    for q, n in (("kuchen", 1), ("café kuchen", 1), ("12,50", 1), ("2.000", 1), ("%", 1), ("_", 0), ("nichts", 0)):
        assert listing(mum, q=q)["total"] == n, q
    assert listing(mum, date_from="2026-01-06", date_to="2026-01-31")["total"] == 1
    assert listing(mum, direction="out")["total"] == 2
    assert len(listing(mum, limit=1, offset=1)["items"]) == 1
    names_ = [s["counterparty_name"] for s in mum.client.get(f"{API}/accounts/{giro['id']}/suggestions").json()]
    assert names_ == ["Muster AG", "Café 100%"]


def test_older_bookings_do_not_change_the_balance(mum, giro):
    """B-M-02: Ältere Umsätze lassen sich ergänzen, ohne dass sich der heutige Saldo ändert."""
    book(mum, giro, "-5.00", "2025-12-20")
    book(mum, giro, "-6.00", "2026-01-01")  # Tag des Anfangssaldos: am Tagesende schon enthalten
    acc = balance(mum, giro)
    assert (acc["balance"], acc["balance_source"], acc["transactions"]) == ("1000.10", "opening", 2)
    imp = preview(mum, volksbank_csv([("30.12.2025", "Laden", "Alt", "-7,00"), *ROWS]))
    assert actions(imp) == ["new"] * 3 and "1 Umsatz liegt nicht nach dem Anfangssaldo" in imp["warnings"][-1]
    apply(mum, imp)
    assert balance(mum, giro)["balance"] == "1057.20"
    # Früherer Stichtag: die Buchungen danach zählen wieder
    body = account_body("Girokonto", iban=IBAN, version=giro["version"], opening_date="2025-12-31")
    assert mum.client.put(f"{API}/accounts/{giro['id']}", json=body).json()["balance"] == "1051.20"


def test_archived_accounts_are_closed_for_bookings(mum, giro):
    tx = book(mum, giro).json()
    mum.client.post(f"{API}/accounts/{giro['id']}/archive", json={"version": giro["version"]})
    assert book(mum, giro).status_code == 400
    assert upload(mum, volksbank_csv(ROWS), giro).status_code == 400
    assert mum.client.delete(f"{API}/transactions/{tx['id']}?version=1").status_code == 400


# --------------------------------------------------------------------------------------------- Import


def test_import_detects_account_and_books_only_after_confirmation(db, mum, giro, documents_dir):
    data = volksbank_csv(ROWS)
    imp = preview(mum, data)
    assert imp["account_id"] == giro["id"] and actions(imp) == ["new", "new"]
    assert listing(mum)["total"] == 0  # B-I-01: ohne Bestätigung wird nichts gebucht
    r = apply(mum, imp)
    assert r.status_code == 200 and r.json()["status"] == "applied" and r.json()["transactions"] == 2
    assert balance(mum, giro)["balance"] == "1057.20"
    # Original verschlüsselt abgelegt und unverändert abrufbar (B-I-04)
    stored = (documents_dir / "imports" / f"{imp['id']}.enc").read_bytes()
    assert b"Supermarkt" not in stored
    r = mum.client.get(f"{API}/imports/{imp['id']}/file")
    assert r.content == data and r.headers["content-disposition"].startswith("attachment")
    # Protokoll ohne Beträge, Texte, IBAN und Dateinamen
    from app.models import AuditEntry

    text = " ".join(f"{a.action} {a.details}" for a in db.scalars(select(AuditEntry)))
    assert "statement.applied" in text
    for secret in ("Supermarkt", "42.90", "42,90", "100.00", IBAN, "umsaetze.csv"):
        assert secret not in text


def test_second_import_with_overlap_creates_no_duplicates(mum, giro):
    apply(mum, preview(mum, volksbank_csv(ROWS)))
    again = preview(mum, volksbank_csv([*ROWS, ("20.01.2026", "Neu GmbH", "Rechnung", "-5,00")]))
    assert actions(again) == ["possible_duplicate", "possible_duplicate", "new"]
    apply(mum, again)
    assert listing(mum)["total"] == 3
    # andere Formate derselben Bank: abweichende Texte, gleiche Umsätze
    camt = preview(mum, camt053([("2026-01-05", "-42.90", "SUPERMARKT", "Kartenzahlung", "R1")], opening="1000.10"))
    assert actions(camt) == ["possible_duplicate"]
    assert actions(preview(mum, MT940)) == ["possible_duplicate", "possible_duplicate"]


@pytest.mark.at("AT-13")
def test_two_equal_bookings_on_one_day_are_both_kept(mum, giro):
    twice = [ROWS[0], ROWS[0]]
    first = preview(mum, volksbank_csv(twice))
    assert actions(first) == ["new", "new"]
    apply(mum, first)
    assert listing(mum)["total"] == 2
    # Ist erst eine gebucht, gilt nur eine als vorhanden – unabhängig von der Reihenfolge der Referenzen
    refs = [("2026-01-20", "-1.00", "A", "x", "R1"), ("2026-01-20", "-1.00", "A", "x", "R2")]
    apply(mum, preview(mum, camt053(refs[:1])), confirm=True)
    assert actions(preview(mum, camt053(refs[::-1]))) == ["new", "duplicate"]


def test_manual_booking_is_merged_and_restored_on_revert(mum, giro):
    manual = book(mum, giro, "-42.90", "2026-01-03", purpose="Wocheneinkauf", note="Feier").json()
    imp = preview(mum, volksbank_csv(ROWS))
    assert actions(imp) == ["match", "new"] and imp["rows"][0]["decision"] == "merge"
    assert imp["rows"][0]["match"]["purpose"] == "Wocheneinkauf"
    done = apply(mum, imp).json()
    assert listing(mum)["total"] == 2
    tx = next(t for t in listing(mum)["items"] if t["id"] == manual["id"])
    assert (tx["source"], tx["booking_date"], tx["note"], tx["purpose"]) == ("import", "2026-01-05", "Feier", "Einkauf")
    assert tx["manual_data"]["purpose"] == "Wocheneinkauf"
    assert done["revert"] == {"removed": 1, "restored": 1, "with_own_data": 0}
    r = mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": done["version"]})
    assert r.status_code == 200 and r.json()["status"] == "preview", r.text
    (tx,) = listing(mum)["items"]
    assert (tx["source"], tx["booking_date"], tx["purpose"], tx["note"]) == (
        "manual", "2026-01-03", "Wocheneinkauf", "Feier",
    )  # fmt: skip
    assert balance(mum, giro)["balance"] == "957.20"
    # danach erneut übernehmbar oder verwerfbar
    assert mum.client.delete(f"{API}/imports/{imp['id']}?version={r.json()['version']}").status_code == 200
    assert mum.client.get(f"{API}/imports").json() == []


def test_decisions_are_respected_and_limited(mum, giro):
    book(mum, giro, "-42.90", "2026-01-05", purpose="Bar bezahlt")
    imp = preview(mum, volksbank_csv(ROWS))

    def decide(imp, i, decision):  # noqa: ANN001, ANN202
        url = f"{API}/imports/{imp['id']}/rows/{imp['rows'][i]['id']}"
        return mum.client.put(url, json={"version": imp["version"], "decision": decision})

    assert decide(imp, 1, "merge").status_code == 400
    imp2 = decide(imp, 0, "import").json()
    assert decide(imp, 1, "skip").status_code == 409  # veraltete Ansicht
    imp3 = decide(imp2, 1, "skip").json()
    assert (imp3["sum_in"], imp3["sum_out"]) == ("0.00", "-42.90")
    apply(mum, imp3)
    assert [t["amount"] for t in listing(mum)["items"]] == ["-42.90", "-42.90"]


def test_preview_is_checked_again_before_booking(mum, giro):
    a, b = preview(mum, volksbank_csv(ROWS)), preview(mum, volksbank_csv(ROWS))
    assert apply(mum, a).status_code == 200
    r = apply(mum, b)
    assert r.status_code == 409
    fresh = mum.client.get(f"{API}/imports/{b['id']}").json()
    assert actions(fresh) == ["possible_duplicate", "possible_duplicate"]
    assert apply(mum, fresh).status_code == 400  # nichts ausgewählt
    assert listing(mum)["total"] == 2


@pytest.mark.at("AT-07")
def test_unreadable_rows_and_wrong_balances_need_confirmation(mum, giro):
    imp = preview(mum, volksbank_csv([*ROWS, ("??", "B", "y", "viel")]))
    assert actions(imp)[-1] == "error" and len(imp["problems"]) == 1
    r = apply(mum, imp)
    assert r.status_code == 400 and r.json()["code"] == "confirm_required" and listing(mum)["total"] == 0
    assert apply(mum, imp, confirm=True).status_code == 200
    # Endsaldo der Datei passt nicht zu den Umsätzen
    bad = preview(mum, camt053([("2026-01-25", "-1.00", "A", "x", "R9")], opening="1057.20", closing="999.00"))
    assert bad["balance"]["ok"] is False and len(bad["problems"]) == 2
    assert apply(mum, bad).status_code == 400
    # stimmiger Auszug braucht keine Bestätigung
    good = preview(mum, camt053([("2026-01-25", "-1.00", "A", "x", "R9")], opening="1057.20"))
    assert good["balance"] == {
        "date": "2026-01-31",
        "file": "1056.20",
        "computed": "1056.20",
        "ok": True,
        "derived": False,
    }
    assert good["problems"] == [] and apply(mum, good).status_code == 200


def test_mapping_is_remembered_and_changed_layout_stops_the_import(mum, giro):
    head = "Tag;Wer;Was;Summe"
    data = f"{head}\n05.01.2026;Laden;Dinge;10,00\n".encode()
    imp = preview(mum, data, giro)
    assert imp["needs_mapping"] and imp["rows"] == []
    assert apply(mum, imp).status_code == 400
    mapping = {"header_row": 1, "invert": True, "columns": {
        "booking_date": "Tag", "counterparty_name": "Wer", "purpose": "Was", "amount": "Summe"}}  # fmt: skip
    r = mum.client.put(f"{API}/imports/{imp['id']}/mapping", json={"version": imp["version"], "mapping": mapping})
    assert r.status_code == 200 and r.json()["rows"][0]["amount"] == "-10.00", r.text
    apply(mum, r.json())
    # nächster Monat: Zuordnung automatisch (B-I-11)
    nxt = preview(mum, f"{head}\n05.02.2026;Laden;Dinge;11,00\n".encode(), giro)
    assert not nxt["needs_mapping"] and nxt["rows"][0]["amount"] == "-11.00"
    # Bank ändert die Spalten: Hinweis statt falscher Buchung
    changed = preview(mum, b"Tag;Wer;Was;Betrag neu\n05.03.2026;Laden;Dinge;12,00\n", giro)
    assert changed["needs_mapping"] and "„Summe“" in changed["warnings"][0]


def test_wrong_account_is_refused(mum, giro):
    other = create(mum, "Anderes", iban=OTHER_IBAN)
    imp = preview(mum, volksbank_csv(ROWS), other)
    assert imp["errors"] and apply(mum, imp, confirm=True).status_code == 400


def test_credit_card_excel(mum):
    card = create(mum, "Kreditkarte", type="kreditkarte", opening_balance="-300.00")
    imp = preview(mum, easybank_xlsx(EASYBANK_ROWS), card)
    assert imp["format"] == "xlsx" and actions(imp) == ["new", "new", "pending", "new"]
    # Kontostand aus Kredit- und Verfügungsrahmen, vorgemerkter Umsatz herausgerechnet (B-I-47)
    assert (imp["balance"]["file"], imp["balance"]["ok"]) == ("-62.89", True)
    assert apply(mum, imp).status_code == 200
    assert balance(mum, card)["balance"] == "-62.89"
    assert actions(preview(mum, easybank_xlsx(EASYBANK_ROWS), card)) == [
        "duplicate", "duplicate", "pending", "possible_duplicate",
    ]  # fmt: skip


def test_own_data_only_on_imported_bookings(mum, giro):
    apply(mum, preview(mum, volksbank_csv(ROWS)))
    tx = listing(mum)["items"][0]
    url = f"{API}/transactions/{tx['id']}"
    body = {"booking_date": "2026-01-15", "amount": "1.00", "purpose": "x", "version": tx["version"]}
    assert mum.client.put(url, json=body).status_code == 400
    assert mum.client.delete(f"{url}?version={tx['version']}").status_code == 400
    r = mum.client.put(f"{url}/own", json={"display_name": "Muster", "note": "Notiz", "version": tx["version"]})
    assert r.json()["display_name"] == "Muster" and r.json()["counterparty_name"] == "Muster AG"
    imp = mum.client.get(f"{API}/imports/{tx['import_id']}").json()
    assert imp["revert"] == {"removed": 2, "restored": 0, "with_own_data": 1}


def test_pdf_without_profile_is_filed(mum, giro):
    from tests.conftest import PDF_BYTES

    assert upload(mum, PDF_BYTES, name="auszug.pdf").status_code == 400  # Konto nötig
    r = upload(mum, PDF_BYTES, giro, "C:\\Bank\\auszug.pdf")
    assert r.status_code == 201 and (r.json()["status"], r.json()["file_name"]) == ("filed", "auszug.pdf")
    assert apply(mum, r.json()).status_code == 409
    assert mum.client.get(f"{API}/imports/{r.json()['id']}/file").content == PDF_BYTES


@pytest.mark.at("AT-07")
def test_easybank_pdf_from_upload_to_balance(mum):
    card = create(mum, "Kreditkarte", type="kreditkarte", iban=IBAN, opening_balance="0.00")
    imp = preview(mum, easybank_pdf())  # Konto anhand der IBAN erkannt
    assert (imp["account_id"], imp["format"], imp["status"]) == (card["id"], "pdf", "preview")
    assert actions(imp) == ["new"] * 3 and imp["mapping"] is None
    assert imp["balance"]["ok"] and imp["balance"]["derived"] and imp["problems"] == []
    done = apply(mum, imp)
    assert done.status_code == 200, done.text
    assert balance(mum, card)["balance"] == "-1041.63"
    # derselbe Umsatz später mit anderem Status: gleiche Referenz, keine Dublette (AT-06)
    billed = [[*r[:6], "abgerechnet", *r[7:]] for r in PDF_ROWS]
    assert actions(preview(mum, easybank_pdf(billed))) == ["duplicate"] * 3
    # unlesbare Zeile und abweichender Kontostand: nur mit Bestätigung
    broken = preview(mum, easybank_pdf([[*PDF_ROWS[0][:3], "?", *PDF_ROWS[0][4:]]], available="1,00"))
    assert actions(broken) == ["error"] and len(broken["problems"]) == 2
    r = mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": done.json()["version"]})
    assert r.status_code == 200 and actions(r.json()) == ["new"] * 3


@pytest.mark.at("AT-07")
def test_changed_pdf_layout_is_filed_with_a_message(mum, giro):
    imp = preview(mum, easybank_pdf(head=["Nummer", *PDF_HEAD[1:]]), giro)
    assert imp["status"] == "filed" and "Aufbau" in imp["warnings"][0]
    assert listing(mum)["total"] == 0


def test_deleting_an_account_removes_bookings_and_files(mum, giro, documents_dir):
    apply(mum, preview(mum, volksbank_csv(ROWS)))
    book(mum, giro)
    assert balance(mum, giro)["transactions"] == 3
    v = giro["version"]
    archived = mum.client.post(f"{API}/accounts/{giro['id']}/archive", json={"version": v}).json()
    r = mum.client.delete(f"{API}/accounts/{giro['id']}?version={archived['version']}")
    assert r.status_code == 200, r.text
    assert listing(mum)["total"] == 0 and list((documents_dir / "imports").iterdir()) == []


@pytest.mark.real_scanner
def test_scanner_unavailable_stores_nothing(mum, giro, documents_dir, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "clamav_port", 1)
    assert upload(mum, volksbank_csv(ROWS)).status_code == 503
    assert mum.client.get(f"{API}/imports").json() == [] and not (documents_dir / "imports").exists()


@pytest.mark.real_scanner
def test_infected_file_is_rejected(mum, giro, documents_dir):
    import os

    if not clamav_available():
        if os.environ.get("BANKING_TEST_REQUIRE_CLAMAV"):
            pytest.fail("ClamAV ist nicht erreichbar")
        pytest.skip("ClamAV ist nicht erreichbar")
    assert upload(mum, volksbank_csv(ROWS)).status_code == 201
    r = upload(mum, EICAR, giro)
    assert r.status_code == 400 and r.json()["code"] == "virus_found"
    assert len(mum.client.get(f"{API}/imports").json()) == 1
