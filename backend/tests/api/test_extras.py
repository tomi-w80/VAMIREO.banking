"""Phase 0.6: Korrekturen, Schlagwörter, Belege, Sammelbuchungen, Vorlagen, Kassensturz, Ordner und Gesamtexport.

Alle Angaben sind frei erfunden.
"""

import io
import json
import os
import time
import uuid
import zipfile
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from tests.api.test_accounts import API, create, family, share  # noqa: F401
from tests.api.test_assignment import add_rule, card, categories, kid, ok, overview, reload, transfer  # noqa: F401
from tests.api.test_transactions import (  # noqa: F401
    actions,
    apply,
    balance,
    book,
    giro,
    listing,
    mum,
    preview,
    scanner,
    upload,
)
from tests.statements import camt053, easybank_pdf, volksbank_csv

PDF = b"%PDF-1.7\n% erfundener Beleg\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


@pytest.fixture(autouse=True)
def storage(monkeypatch, tmp_path):  # noqa: ANN001, ANN201
    from app.core.config import get_settings

    (tmp_path / "inbox").mkdir()
    monkeypatch.setattr(get_settings(), "documents_dir", tmp_path / "documents")
    monkeypatch.setattr(get_settings(), "inbox_dir", tmp_path / "inbox")
    return tmp_path


def today():  # noqa: ANN201
    from app.core.time import berlin_today

    return berlin_today()


def files_of(storage, kind):  # noqa: ANN001, ANN201
    return sorted(p.stem for p in (storage / "documents" / kind).glob("*.enc"))


# --------------------------------------------------------------------------------------------- Korrekturen (B-I-22)


def correct(session, imp, row, **values):  # noqa: ANN001, ANN201
    body = {k: row[k] for k in ("booking_date", "amount", "counterparty_name", "purpose")} | values
    url = f"{API}/imports/{imp['id']}/rows/{row['id']}/values"
    return session.client.put(url, json={**body, "version": imp["version"]})


ROWS = [("05.01.2026", "Supermarkt Beispiel", "Einkauf", "-42,90"), ("15.01.2026", "Muster AG", "Erstattung", "1OO,00")]


def test_unreadable_row_is_corrected_marked_and_booked(mum, giro):  # noqa: F811
    imp = preview(mum, volksbank_csv(ROWS), giro)
    assert actions(imp) == ["new", "error"] and imp["problems"]
    broken = imp["rows"][1]
    assert broken["amount"] is None
    assert correct(mum, imp, broken, amount="0.00").status_code == 422
    imp = ok(correct(mum, imp, broken, amount="100.00"))
    row = imp["rows"][1]
    assert (row["action"], row["decision"], row["amount"]) == ("new", "import", "100.00")
    assert row["original"] == {"amount": None} and not imp["problems"]
    # veraltete Ansicht überschreibt nichts
    assert correct(mum, {**imp, "version": 1}, row).status_code == 409
    imp = ok(apply(mum, imp))
    booked = next(t for t in listing(mum)["items"] if t["amount"] == "100.00")
    assert booked["corrected"] == {"amount": None}
    assert balance(mum, giro)["balance"] == "1057.20"
    # Nach der Rücknahme ist die Berichtigung noch da
    imp = ok(mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": imp["version"]}))
    assert imp["rows"][1]["original"] == {"amount": None} and imp["rows"][1]["amount"] == "100.00"
    assert imp["rows"][1]["decision"] == "import"
    url = f"{API}/imports/{imp['id']}/rows/{imp['rows'][1]['id']}/values?version={imp['version']}"
    imp = ok(mum.client.delete(url))
    assert actions(imp) == ["new", "error"] and imp["rows"][1]["original"] is None
    assert imp["rows"][1]["messages"]


def test_correction_is_matched_again(mum, giro):  # noqa: F811
    book(mum, giro, "-24.90", "2026-01-05")
    imp = preview(mum, volksbank_csv(ROWS[:1]), giro)
    assert actions(imp) == ["new"]
    imp = ok(correct(mum, imp, imp["rows"][0], amount="-24.90", counterparty_name="Markt"))
    row = imp["rows"][0]
    assert (row["action"], row["decision"]) == ("match", "merge")
    assert row["original"] == {"amount": "-42.90", "counterparty_name": "Supermarkt Beispiel"}
    # Gelesene Werte wieder eingetragen: keine Berichtigung mehr
    back = ok(correct(mum, imp, row, amount="-42.90", counterparty_name="Supermarkt Beispiel"))["rows"][0]
    assert back["original"] is None and back["action"] == "new" and back["decision"] == "import"


def test_corrected_amount_counts_in_the_balance_check(mum, giro):  # noqa: F811
    # Endsaldo passt nur zu -50,00
    data = camt053([("2026-01-05", "-42.90", "Markt", "Einkauf", "REF-1")], opening="1000.10", closing="950.10")
    r = upload(mum, data, name="auszug.xml")
    imp = r.json()
    assert r.status_code == 201, r.text
    assert any("Endsaldo" in p for p in imp["problems"])
    imp = ok(correct(mum, imp, imp["rows"][0], amount="-50.00"))
    assert imp["problems"] == [] and imp["balance"]["ok"]


# --------------------------------------------------------------------------------------------- Schlagwörter (B-C-09)


def tags(session):  # noqa: ANN001, ANN201
    return {t["name"]: t["count"] for t in ok(session.client.get(f"{API}/tags"))}


def test_tags_are_shared_only_through_visible_accounts(mum, giro, kid):  # noqa: F811
    pocket = kid.account
    first = book(mum, giro, tags=["Urlaub 2027", "#Hotel", "urlaub 2027"]).json()
    assert first["tags"] == ["Urlaub 2027", "Hotel"]
    second = book(mum, pocket, tags=["urlaub 2027"]).json()
    assert second["tags"] == ["Urlaub 2027"]  # vorhandene Schreibweise
    assert tags(mum) == {"Hotel": 1, "Urlaub 2027": 2} and tags(kid) == {"Urlaub 2027": 1}
    assert listing(mum, tag="Urlaub 2027")["total"] == 2 and listing(mum, tag="Hotel")["sum_out"] == "-10.00"
    assert listing(mum, q="hotel")["total"] == 1
    # Umbenennen wirkt nur auf Konten, die die Person bearbeiten darf
    changed = ok(kid.client.put(f"{API}/tags", json={"name": "Urlaub 2027", "new_name": "Ferien"}))
    assert changed == {"changed": 1} and tags(mum) == {"Ferien": 1, "Hotel": 1, "Urlaub 2027": 1}
    assert kid.client.put(f"{API}/tags", json={"name": "Hotel", "new_name": None}).status_code == 404
    # Zusammenführen und entfernen
    ok(mum.client.put(f"{API}/tags", json={"name": "Hotel", "new_name": "urlaub 2027"}))
    assert reload(mum, first)["tags"] == ["Urlaub 2027"]
    ok(mum.client.put(f"{API}/tags", json={"name": "Ferien", "new_name": None}))
    assert tags(mum) == {"Urlaub 2027": 1}


def test_tags_for_several_bookings_and_in_the_csv(mum, giro):  # noqa: F811
    ids = [book(mum, giro).json()["id"] for _ in range(2)]
    change = {"ids": ids, "add": ["Garten"]}
    assert ok(mum.client.post(f"{API}/transactions/tag", json=change)) == {"changed": 2}
    assert ok(mum.client.post(f"{API}/transactions/tag", json=change)) == {"changed": 0}
    csv = mum.client.get(f"{API}/transactions/export", params={"tag": "Garten"}).content.decode("utf-8-sig")
    assert "Schlagwörter" in csv.splitlines()[0] and csv.count("Garten") == 2
    assert ok(mum.client.post(f"{API}/transactions/tag", json={"ids": ids, "remove": ["garten"]})) == {"changed": 2}
    assert mum.client.post(f"{API}/transactions/tag", json={"ids": ids}).status_code == 422
    assert book(mum, giro, tags=["a;b"]).status_code == 422 and book(mum, giro, tags=["x"] * 11).status_code == 422
    full = book(mum, giro, tags=[f"t{n}" for n in range(10)]).json()
    assert mum.client.post(f"{API}/transactions/tag", json={"ids": [full["id"]], "add": ["elf"]}).status_code == 400


# --------------------------------------------------------------------------------------------- Belege (B-C-10)


def attach(session, tx, data=PDF, name="rechnung.pdf"):  # noqa: ANN001, ANN201
    return session.client.post(f"{API}/transactions/{tx['id']}/receipts", files={"file": (name, data)})


def test_receipts_are_encrypted_and_follow_the_account_access(storage, family, mum, giro, kid):  # noqa: F811
    tx = book(mum, giro).json()
    out = attach(mum, tx, name="C:\\Belege\\rechnung.pdf")
    assert out.status_code == 201, out.text
    receipt = out.json()["receipts"][0]
    assert (receipt["file_name"], receipt["mime"]) == ("rechnung.pdf", "application/pdf")
    stored = storage / "documents" / "receipts" / f"{receipt['id']}.enc"
    assert b"PDF" not in stored.read_bytes()
    r = mum.client.get(f"{API}/receipts/{receipt['id']}/file")
    assert r.content == PDF and r.headers["content-disposition"].startswith("attachment")
    for method, path in (("GET", f"/receipts/{receipt['id']}/file"), ("DELETE", f"/receipts/{receipt['id']}")):
        assert kid.client.request(method, API + path).status_code == 404
        assert family["technik"].client.request(method, API + path).status_code == 403
    assert attach(kid, tx, PNG).status_code == 404
    share(mum, giro, kid, "view")
    assert kid.client.get(f"{API}/receipts/{receipt['id']}/file").status_code == 200
    assert kid.client.delete(f"{API}/receipts/{receipt['id']}").status_code == 403
    assert listing(mum, receipt=True)["total"] == 1 and listing(mum, receipt=False)["total"] == 0
    assert ok(mum.client.delete(f"{API}/receipts/{receipt['id']}"))["receipts"] == [] and not stored.exists()


def test_receipts_are_checked_by_content(mum, giro):  # noqa: F811
    tx = book(mum, giro).json()
    for data in (b"", b"<svg onload=alert(1)>", b"MZ\x90\x00", b"%PDF-" + b"x" * (10 * 1024 * 1024)):
        assert attach(mum, tx, data, "bild.png").status_code == 400
    assert attach(mum, tx, PNG, "bild.exe").json()["receipts"][0]["mime"] == "image/png"
    assert attach(mum, tx, PNG).status_code == 400  # dieselbe Datei


def test_receipt_files_disappear_with_their_booking(storage, db, mum, giro):  # noqa: F811
    from app.services import files

    tx = book(mum, giro).json()
    tx = attach(mum, tx).json()
    ok(mum.client.delete(f"{API}/transactions/{tx['id']}?version={tx['version']}"))
    assert files_of(storage, "receipts") == []
    # Import zurücknehmen
    imp = ok(apply(mum, preview(mum, volksbank_csv(ROWS[:1]), giro)))
    attach(mum, listing(mum)["items"][0])
    imp = ok(mum.client.get(f"{API}/imports/{imp['id']}"))
    assert imp["revert"]["with_own_data"] == 1 and len(files_of(storage, "receipts")) == 1
    ok(mum.client.post(f"{API}/imports/{imp['id']}/revert", json={"version": imp["version"]}))
    assert files_of(storage, "receipts") == []
    # Konto löschen
    attach(mum, book(mum, giro).json())
    acc = ok(mum.client.post(f"{API}/accounts/{giro['id']}/archive", json={"version": balance(mum, giro)["version"]}))
    ok(mum.client.delete(f"{API}/accounts/{giro['id']}?version={acc['version']}"))
    assert files_of(storage, "receipts") == [] == files_of(storage, "imports")
    # Verwaiste Dateien räumt der Hintergrunddienst auf, frische und fremde lässt er liegen
    folder = storage / "documents" / "receipts"
    old, new, other = folder / f"{uuid.uuid4()}.enc", folder / f"{uuid.uuid4()}.enc", folder / "notiz.enc"
    for p in (old, new, other):
        p.write_bytes(b"x")
    for p in (old, other):
        os.utime(p, (time.time() - 7200,) * 2)
    assert files.sweep(db) == 1 and not old.exists() and new.exists() and other.exists()


# --------------------------------------------------------------------------------------------- Sammelbuchung (B-U-09)


def test_collective_booking_with_fee(mum, giro, card):  # noqa: F811
    wallet = create(mum, "Haushaltskasse", type="bargeld")
    total = book(mum, giro, "-152.50", "2026-02-05", purpose="Sammelauftrag").json()
    a = book(mum, card, "100.00", "2026-02-06").json()
    b = book(mum, wallet, "50.00", "2026-02-04").json()
    book(mum, wallet, "-5.00", "2026-02-04")
    found = ok(mum.client.get(f"{API}/transactions/{total['id']}/candidates"))
    assert {c["transaction_id"] for c in found} == {a["id"], b["id"]}
    fee = next(c["id"] for n, c in categories(mum).items() if n.startswith("Bank"))
    parts = [c["part_id"] for c in found]
    body = {"version": total["version"], "part_ids": parts, "rest_category_id": fee, "rest_note": "Gebühr"}
    url = f"{API}/transactions/{total['id']}/collective"
    done = ok(mum.client.put(url, json=body))
    assert sorted(Decimal(p["amount"]) for p in done["parts"]) == [Decimal(-100), Decimal(-50), Decimal("-2.50")]
    rest = done["parts"][-1]
    assert rest["transfer"] is None and (rest["category_id"], rest["note"]) == (fee, "Gebühr")
    assert all(p["transfer"]["status"] == "linked" for p in done["parts"][:2])
    # Nur die Gebühr zählt als Ausgabe; die Kontostände ändern sich nicht
    page = listing(mum, date_from="2026-02-01")
    assert (page["sum_in"], page["sum_out"]) == ("0.00", "-7.50")
    assert balance(mum, giro)["balance"] == "847.60"
    assert mum.client.put(url, json={**body, "version": done["version"]}).status_code == 400


def test_collective_booking_rejects_unsuitable_counterparts(family, mum, giro, card, kid):  # noqa: F811
    total = book(mum, giro, "-100.00", "2026-02-05").json()
    url = f"{API}/transactions/{total['id']}/collective"

    def attempt(session, *txs):  # noqa: ANN001, ANN002, ANN202
        parts = [t["parts"][0]["id"] for t in txs]
        return session.client.put(url, json={"version": reload(mum, total)["version"], "part_ids": parts})

    own, wrong = book(mum, giro, "50.00").json(), book(mum, card, "-50.00").json()
    single = book(mum, card, "100.00", "2025-06-01").json()
    assert [attempt(mum, t).status_code for t in (own, wrong, single)] == [400, 400, 400]
    assert attempt(kid, single).status_code == 404
    assert len(reload(mum, total)["parts"]) == 1 and reload(mum, total)["parts"][0]["transfer"] is None


def test_collective_booking_resolves_an_expected_transfer(mum, giro, card):  # noqa: F811
    add_rule(mum, name="Karte", text="Abrechnung", category_id=None, transfer_account_id=card["id"])
    total = book(mum, giro, "-90.00", "2026-02-05", purpose="Abrechnung").json()
    assert transfer(total)["status"] == "expected"
    credits = [book(mum, card, a, "2026-02-06").json() for a in ("60.00", "30.00")]
    body = {"version": reload(mum, total)["version"], "part_ids": [c["parts"][0]["id"] for c in credits]}
    done = ok(mum.client.put(f"{API}/transactions/{total['id']}/collective", json=body))
    assert [p["amount"] for p in done["parts"]] == ["-60.00", "-30.00"] and overview(mum)["waiting"] == []


# --------------------------------------------------------------------------------------------- Kassensturz (B-I-34)


def count(session, account, counted, expected, **extra):  # noqa: ANN001, ANN201
    body = {"counted": counted, "expected": expected, **extra}
    return session.client.post(f"{API}/accounts/{account['id']}/cash-count", json=body)


def test_cash_count_books_the_marked_difference(mum, giro, kid):  # noqa: F811
    wallet = create(mum, "Geldbörse", type="bargeld", opening_balance="80.00")
    book(mum, wallet, "-15.00")
    assert count(mum, wallet, "60.00", "80.00").status_code == 409
    tx = ok(count(mum, wallet, "60.50", "65.00"))
    assert (tx["amount"], tx["adjustment"], tx["purpose"]) == ("-4.50", True, "Differenz aus Kassensturz")
    assert balance(mum, wallet)["balance"] == "60.50" and ok(count(mum, wallet, "60.50", "60.50")) is None
    assert count(mum, giro, "1.00", "1000.10").status_code == 400
    assert count(mum, wallet, "-1.00", "60.50").status_code == 422
    assert count(kid, wallet, "1.00", "60.50").status_code == 404


# --------------------------------------------------------------------------------------------- Vorlagen (B-I-33)


def template(account, **extra):  # noqa: ANN001, ANN201
    return {
        "account_id": account["id"], "amount": "-20.00", "purpose": "Taschengeld", "interval": "monthly",
        "next_date": today().isoformat(), **extra,
    }  # fmt: skip


def add_template(session, account, **extra):  # noqa: ANN001, ANN201
    return ok(session.client.post(f"{API}/booking-templates", json=template(account, **extra)), 201)


def run_due(db):  # noqa: ANN001, ANN201
    from app.services.booking_templates import run_due

    return run_due(db)


def bell(session):  # noqa: ANN001, ANN201
    return [n["type"] for n in ok(session.client.get(f"{API}/notifications"))]


def test_automatic_template_books_every_missed_date_once(db, mum, giro):  # noqa: F811
    first = today() - timedelta(days=21)
    add_template(mum, giro, interval="weekly", next_date=first.isoformat(), automatic=True, tags=["Kinder"])
    assert run_due(db)["booked"] == 4 and run_due(db)["booked"] == 0
    page = listing(mum)
    assert page["total"] == 4 and page["items"][0]["tags"] == ["Kinder"]
    assert page["items"][-1]["booking_date"] == first.isoformat()
    t = ok(mum.client.get(f"{API}/booking-templates"))[0]
    assert t["next_date"] == (today() + timedelta(days=7)).isoformat() and not t["due"]


def test_template_as_transfer_creates_both_sides(db, mum, giro, kid):  # noqa: F811
    pocket = kid.account
    before = Decimal(balance(mum, pocket)["balance"])
    add_template(mum, giro, counter_account_id=pocket["id"], automatic=True, end_date=today().isoformat())
    assert run_due(db)["booked"] == 1
    assert Decimal(balance(mum, pocket)["balance"]) == before + 20
    # Das Kind sieht weder die Vorlage noch das andere Konto
    assert ok(kid.client.get(f"{API}/booking-templates")) == []
    assert ok(mum.client.get(f"{API}/booking-templates"))[0]["next_date"] is None


def test_due_template_is_reported_booked_and_skipped_by_hand(db, family, mum, giro, kid):  # noqa: F811
    t = add_template(mum, giro, next_date=(today() - timedelta(days=1)).isoformat())[0]
    assert t["due"] and ok(mum.client.get(f"{API}/tasks"))["templates"] == 1
    run_due(db)
    run_due(db)
    assert bell(mum) == ["template_due"] and listing(mum)["total"] == 0
    url = f"{API}/booking-templates/{t['id']}"
    assert kid.client.post(f"{url}/book", json={"version": t["version"]}).status_code == 404
    assert mum.client.post(f"{url}/book", json={"version": t["version"], "amount": "5.00"}).status_code == 400
    after = ok(mum.client.post(f"{url}/book", json={"version": t["version"], "amount": "-25.00"}))[0]
    assert listing(mum)["items"][0]["amount"] == "-25.00" and not after["due"]
    assert mum.client.post(f"{url}/skip", json={"version": after["version"]}).status_code == 400
    body = {**template(giro, interval="weekly"), "version": after["version"]}
    changed = ok(mum.client.put(url, json=body))[0]
    assert changed["due"]
    skipped = ok(mum.client.post(f"{url}/skip", json={"version": changed["version"]}))[0]
    assert skipped["next_date"] == (today() + timedelta(days=7)).isoformat() and listing(mum)["total"] == 1
    assert ok(mum.client.delete(f"{url}?version={skipped['version']}")) == []


def test_automatic_template_needs_the_current_rights_of_its_owner(db, mum, giro, kid):  # noqa: F811
    share(mum, giro, kid, "edit")
    add_template(kid, giro, automatic=True)
    share(mum, giro, kid, "view")
    counts = run_due(db)
    assert (counts["booked"], counts["failed"]) == (0, 1) and listing(mum)["total"] == 0
    assert bell(kid) == ["template_failed"]


def test_template_input_is_checked_and_pauses_without_counter_account(mum, giro, card):  # noqa: F811
    for extra in (
        {"amount": "0"}, {"purpose": " "}, {"counter_account_id": giro["id"]}, {"next_date": "2099-01-01"},
        {"end_date": "2020-01-01"}, {"interval": "daily"},
    ):  # fmt: skip
        r = mum.client.post(f"{API}/booking-templates", json=template(giro, **extra))
        assert r.status_code in (400, 422), extra
    add_template(mum, giro, counter_account_id=card["id"])
    acc = ok(mum.client.post(f"{API}/accounts/{card['id']}/archive", json={"version": card["version"]}))
    ok(mum.client.delete(f"{API}/accounts/{card['id']}?version={acc['version']}"))
    t = ok(mum.client.get(f"{API}/booking-templates"))[0]
    assert (t["is_active"], t["counter_account_id"]) == (False, None)


# --------------------------------------------------------------------------------------------- Ordner (B-I-06)


def drop(storage, folder, name, data, age=120):  # noqa: ANN001, ANN201
    path = storage / "inbox" / folder / name
    path.write_bytes(data)
    os.utime(path, (time.time() - age,) * 2)
    return path


def scan(db):  # noqa: ANN001, ANN201
    from app.services.inbox import scan

    db.expire_all()
    return scan(db)


def watch(session, account, folder="giro", automatic=False):  # noqa: ANN001, ANN201
    url = f"{API}/accounts/{account['id']}/inbox"
    return session.client.put(url, json={"folder": folder, "automatic": automatic})


GOOD = camt053([("2026-01-05", "-42.90", "Markt", "Einkauf", "REF-1")], opening="1000.10", closing="957.20")


def test_watched_folder_presents_files_for_review(storage, db, mum, giro):  # noqa: F811
    assert ok(watch(mum, giro, "Giro"))["folder"] == "giro"
    path = drop(storage, "giro", "auszug.xml", GOOD)
    fresh = drop(storage, "giro", "kopiert-noch.xml", b"<", age=0)
    drop(storage, "giro", ".versteckt", b"x")
    os.symlink("/etc/hostname", storage / "inbox" / "giro" / "link.csv")
    assert scan(db) == {"read": 1, "applied": 0, "failed": 0}
    assert not path.exists() and (path.parent / "eingelesen" / "auszug.xml").exists() and fresh.exists()
    imp = ok(mum.client.get(f"{API}/imports"))[0]
    assert imp["status"] == "preview" and bell(mum) == ["import_review"] and listing(mum)["total"] == 0
    assert ok(mum.client.get(f"{API}/tasks"))["imports"] == 1
    # dieselbe Datei noch einmal: nichts Neues, die ältere wird nicht überschrieben
    drop(storage, "giro", "auszug.xml", GOOD)
    scan(db)
    assert len(ok(mum.client.get(f"{API}/imports"))) == 1 and (path.parent / "eingelesen" / "auszug (1).xml").exists()


def test_watched_folder_applies_only_clean_files(storage, db, mum, giro):  # noqa: F811
    ok(watch(mum, giro, automatic=True))
    wrong = camt053(
        [("2026-01-07", "-1.00", "Markt", "Einkauf", "REF-2")], opening="957.20", closing="900.00", day="2026-02-28"
    )
    without_balance = volksbank_csv([("09.01.2026", "Muster", "Test", "-3,00")])
    drop(storage, "giro", "1.xml", GOOD)
    drop(storage, "giro", "2.xml", wrong)
    drop(storage, "giro", "3.csv", without_balance)
    drop(storage, "giro", "4.csv", b"\x00\x01\x02")
    assert scan(db) == {"read": 3, "applied": 1, "failed": 1}
    assert [t["amount"] for t in listing(mum)["items"]] == ["-42.90"]
    assert sorted(bell(mum)) == ["import_failed", "import_review", "import_review"]
    assert (storage / "inbox" / "giro" / "fehler" / "4.csv").exists()
    state = ok(mum.client.get(f"{API}/accounts/{giro['id']}/inbox"))
    assert "Dateiart" in state["last_error"]


def test_watched_folder_is_a_matter_of_managing(storage, db, family, mum, giro, kid):  # noqa: F811
    share(mum, giro, kid, "edit")
    assert watch(kid, giro).status_code == 403
    share(mum, giro, kid, "manage")
    for bad in ("../x", "a/b", "", "Ünter", ".x"):
        assert watch(mum, giro, bad).status_code == 422
    ok(watch(kid, giro))
    other = create(mum, "Zweitkonto")
    taken = watch(mum, other)
    assert taken.status_code == 400 and "Girokonto" not in taken.text
    # Entzogene Rechte wirken sofort
    share(mum, giro, kid, "view")
    drop(storage, "giro", "auszug.xml", GOOD)
    assert scan(db)["failed"] == 1 and ok(mum.client.get(f"{API}/imports")) == []
    ok(mum.client.delete(f"{API}/accounts/{giro['id']}/inbox"))
    assert ok(mum.client.get(f"{API}/accounts/{giro['id']}/inbox"))["folder"] is None
    (storage / "inbox").rename(storage / "weg")
    assert watch(mum, giro).status_code == 400 and scan(db) == {"read": 0, "applied": 0, "failed": 0}


def test_unavailable_scanner_leaves_the_file(storage, db, mum, giro, monkeypatch):  # noqa: F811
    from app.services import clamav

    def fail(data):  # noqa: ANN001, ANN202
        raise clamav.ScannerUnavailable

    ok(watch(mum, giro))
    path = drop(storage, "giro", "auszug.xml", GOOD)
    monkeypatch.setattr(clamav, "scan", fail)
    assert scan(db)["failed"] == 0 and path.exists() and bell(mum) == []


# --------------------------------------------------------------------------------------------- Gesamtexport (B-M-03)


def test_full_export_contains_everything_but_secrets(db, family, mum, giro, kid):  # noqa: F811
    from app.models import AuditEntry, User

    imp = preview(mum, easybank_pdf(), create(mum, "Karte: easybank", type="kreditkarte"))
    ok(apply(mum, imp, True))
    tx = book(mum, giro, tags=["Urlaub"]).json()
    attach(mum, tx, PNG, "strand.png")
    for person, status in ((kid, 403), (family["oma"], 403), (family["technik"], 403)):
        assert person.client.post(f"{API}/household/export").status_code == status
    r = mum.client.post(f"{API}/household/export")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    assert zf.testzip() is None
    listed = zf.namelist()
    assert "umsaetze.csv" in listed and "Urlaub" in zf.read("umsaetze.csv").decode("utf-8-sig")
    receipt = next(n for n in listed if n.startswith("belege/Girokonto/2026-01-10_"))
    assert zf.read(receipt) == PNG and receipt.endswith("_strand.png")
    statement = next(n for n in listed if n.startswith("kontoauszuege/Karte_ easybank/"))
    assert zf.read(statement).startswith(b"%PDF-")
    data = {n: json.loads(zf.read(n)) for n in listed if n.endswith(".json")}
    assert len(data["daten/transactions.json"]) == listing(mum)["total"]
    assert {a["name"] for a in data["daten/accounts.json"]} >= {"Girokonto", "Karte: easybank"}
    text = r.content + b"".join(zf.read(n) for n in listed)
    user = db.scalar(select(User).where(User.username == "mutter.test"))
    assert user.password_hash.encode() not in text and b"password" not in text and b"_enc" not in text
    assert db.scalar(select(AuditEntry.id).where(AuditEntry.action == "household.exported"))


def test_full_export_keeps_personal_budgets_private(db, mum, giro, kid):  # noqa: F811
    category = categories(mum)["Lebensmittel"]["id"]
    for person, amount in ((mum, "310.00"), (kid, "13.37")):
        r = person.client.put(f"{API}/budgets", json={"category_id": category, "month": "2026-06-01", "amount": amount})
        assert r.status_code == 200, r.text
    zf = zipfile.ZipFile(io.BytesIO(mum.client.post(f"{API}/household/export").content))
    assert [b["amount"] for b in json.loads(zf.read("daten/budgets.json"))] == ["310.00"]
    assert "persönliche Budgets, Hinweise und Bankzugänge anderer Personen" in zf.read("LIESMICH.txt").decode()


def test_full_export_survives_a_missing_file(storage, mum, giro):  # noqa: F811
    attach(mum, book(mum, giro).json())
    for p in (storage / "documents" / "receipts").iterdir():
        p.unlink()
    zf = zipfile.ZipFile(io.BytesIO(mum.client.post(f"{API}/household/export").content))
    assert any(n.startswith("belege/") and n.endswith(".FEHLT.txt") for n in zf.namelist())


def test_audit_never_mentions_names_or_amounts(db, storage, mum, giro):  # noqa: F811
    from app.models import AuditEntry

    tx = book(mum, giro, "-77.77", tags=["Geheimwort"]).json()
    attach(mum, tx, name="geheimwort.pdf")
    ok(watch(mum, giro, "geheimwort"))
    ok(mum.client.put(f"{API}/tags", json={"name": "Geheimwort", "new_name": "Geheimwort 2"}))
    text = json.dumps([a.details for a in db.scalars(select(AuditEntry))], ensure_ascii=False).lower()
    assert "geheimwort" not in text and "77.77" not in text
