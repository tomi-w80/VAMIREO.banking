"""Kontoauszüge lesen: Formate, Zahlen, Schutz vor schädlichen Dateien (B-I-02, B-I-10, B-I-40 bis B-I-45)."""

import io
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from app.domain import bank_statements as bs
from app.domain import statement_files as sf
from app.domain import statement_tables as st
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


def read(data: bytes, mapping=None):  # noqa: ANN001, ANN201
    kind = sf.detect(data)
    return st.parse_table(kind, data, mapping or {}) if kind in ("csv", "xlsx", "pdf") else bs.parse(data, kind)


def test_volksbank_csv_is_mapped_without_help() -> None:
    r = read(volksbank_csv([("05.01.2026", "Bäckerei Beispiel", "Einkauf", "-1.234,56"),
                            ("06.01.2026", "Muster AG", "Gehalt", "2000,00")]))  # fmt: skip
    assert not r.needs_mapping and not r.warnings
    first, second = r.entries
    assert (first.booking_date, first.amount, first.counterparty_name) == (
        date(2026, 1, 5), Decimal("-1234.56"), "Bäckerei Beispiel",
    )  # fmt: skip
    assert second.amount == Decimal("2000.00")
    assert r.statements[0].account_iban == IBAN


def test_csv_with_preamble_cp1252_and_debit_credit_columns() -> None:
    text = (
        "Umsätze;Musterkonto\n\nBuchungstag;Empfänger;Verwendungszweck;Soll;Haben\n"
        '"05.01.26";Café;Kaffee;3,50;\n06.01.26;Zins;;;1,00\n'
    )
    r = read(text.encode("cp1252"))
    assert r.mapping["header_row"] == 3
    assert [e.amount for e in r.entries] == [Decimal("-3.50"), Decimal("1.00")]
    assert r.entries[0].counterparty_name == "Café"


@pytest.mark.parametrize(
    ("raw", "decimal", "expected"),
    [
        ("1.234,56", ",", "1234.56"), ("-5", ",", "-5.00"), ("5,5-", ",", "-5.50"), ("−7,00 €", ",", "-7.00"),
        ("1,234.56", ".", "1234.56"), ("+3,10", ",", "3.10"),
        # unklare Schreibweisen werden nie geraten
        ("12.50", ",", None), ("1.23,45", ",", None), ("1,234", ",", None), ("abc", ",", None), ("", ",", None),
        ("1,005", ",", None), ("1--2", ",", None),
        (Decimal("12.1"), ",", "12.10"), (Decimal("0.30000000000000004"), ",", "0.30"), (Decimal("1.005"), ",", None),
    ],
)  # fmt: skip
def test_amounts_are_exact_or_rejected(raw, decimal, expected) -> None:  # noqa: ANN001
    assert st.parse_amount(raw, decimal) == (Decimal(expected) if expected else None)


def test_easybank_excel_layout() -> None:
    r = read(easybank_xlsx(EASYBANK_ROWS))
    assert not r.needs_mapping
    # doppelte Spalte „Buchungsdatum“: beide Werte bleiben erhalten (B-I-41)
    assert r.headers.count("Buchungsdatum (2)") == 1
    a, b, pending, payment = r.entries
    assert (a.amount, a.bank_reference, a.card_last4) == (Decimal("-42.90"), "REF-0001", "1234")
    assert a.booking_date and a.value_date and (a.value_date, a.booking_date) == (date(2026, 1, 3), date(2026, 1, 5))
    assert (b.amount, b.original_amount, b.card_last4) == (Decimal("-19.99"), "21,50 USD", "5678")
    assert pending.pending and not payment.pending
    # von Excel gekürzte Referenz gilt nicht als eindeutig (B-I-42)
    assert payment.bank_reference is None and payment.amount == Decimal("300.00")
    assert r.statements[0].entry_sum == Decimal("237.11")


def test_full_card_numbers_are_never_kept() -> None:
    r = read(volksbank_csv([("05.01.2026", "Laden", "Karte 4111 1111 1111 1111 Danke", "-1,00")]))
    assert r.entries[0].purpose == "Karte •••• 1111 Danke"
    # gewöhnliche 16-stellige Nummer mit falscher Prüfziffer bleibt lesbar
    r = read(volksbank_csv([("05.01.2026", "Laden", "Vertrag 1234567890123456", "-1,00")]))
    assert r.entries[0].purpose == "Vertrag 1234567890123456"


def test_unreadable_rows_are_reported() -> None:
    r = read(volksbank_csv([("05.01.2026", "A", "x", "-1,00"), ("gestern", "B", "y", "viel")]))
    assert not r.entries[0].errors
    assert len(r.entries[1].errors) == 2 and "Zeile 3" in r.entries[1].errors[0]


def test_changed_layout_is_not_guessed() -> None:
    data = volksbank_csv([("05.01.2026", "A", "x", "-1,00")])
    r = read(data, {"columns": {"booking_date": "Datum", "amount": "Betrag"}})
    assert r.needs_mapping and not r.entries and "„Datum“" in r.warnings[0]


def test_sign_rule_for_cards_with_positive_spending() -> None:
    r = read(volksbank_csv([("05.01.2026", "A", "x", "10,00")]), {"invert": True})
    assert r.entries[0].amount == Decimal("-10.00")


def test_camt_and_mt940() -> None:
    entries = [
        ("2026-01-05", "-42.90", "Supermarkt", "Einkauf", "R1"),
        ("2026-01-15", "100.00", "Muster", "Geld", "R2"),
    ]
    r = read(camt053(entries))
    assert r.format == "camt.053" and r.statements[0].balance_ok
    assert [(e.amount, e.counterparty_name, e.bank_reference) for e in r.entries] == [
        (Decimal("-42.90"), "Supermarkt", "R1"), (Decimal("100.00"), "Muster", "R2"),
    ]  # fmt: skip
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("a.xml", camt053(entries))
    assert len(read(buf.getvalue()).entries) == 2
    m = read(MT940)
    assert m.format == "mt940" and m.statements[0].balance_ok
    assert m.entries[0].purpose == "Einkauf Beispielmarkt" and m.entries[0].amount == Decimal("-42.90")


def _patched_xlsx(change) -> bytes:  # noqa: ANN001
    src = zipfile.ZipFile(io.BytesIO(easybank_xlsx(EASYBANK_ROWS)))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for info in src.infolist():
            zf.writestr(info.filename, change(info.filename, src.read(info)))
        for name, data in change(None, b"") or []:
            zf.writestr(name, data)
    return out.getvalue()


BOMB = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]>'


@pytest.mark.parametrize(
    "data",
    [
        b"", b"\x89PNG\r\n\x1a\n\x00\x00", b"MZ\x90\x00\x03", b"\xd0\xcf\x11\xe0rest", b"PK\x03\x04kaputt",
        BOMB + b"<Document/>", b"<html><body>kein Auszug</body></html>",
        _patched_xlsx(lambda n, d: [("xl/vbaProject.bin", b"x")] if n is None else d),
        _patched_xlsx(lambda n, d: [] if n is None else (BOMB + b"<worksheet/>" if "sheet1" in n else d)),
        _patched_xlsx(lambda n, d: [] if n is None else (b"<kaputt" if "sheet1" in n else d)),
    ],
)  # fmt: skip
def test_harmful_or_foreign_files_are_rejected(data: bytes) -> None:
    with pytest.raises(bs.StatementFormatError):
        read(data)


def test_formulas_are_never_evaluated() -> None:
    row = ("REF-9", "03.01.2026", "05.01.2026", "=1+1", "Formel", "Berechnet", "", "")
    entry = read(easybank_xlsx([row])).entries[0]
    assert entry.amount is None and entry.errors


def test_easybank_pdf_is_read_completely() -> None:
    r = read(easybank_pdf())
    assert r.format == "pdf" and not r.needs_mapping and not r.warnings
    a, b, c = r.entries
    # zuerst Belegdatum, dann Buchungstag (B-I-41)
    assert (a.value_date, a.booking_date, a.amount) == (date(2026, 1, 24), date(2026, 1, 25), Decimal("-7.10"))
    assert (a.counterparty_name, a.purpose) == ("Markt", "MARKT Musterstadt DE")
    assert (a.bank_reference, a.card_last4, a.original_amount) == ("70000000000000000000001", "1234", None)
    assert (b.amount, b.card_last4) == (Decimal("-14.54"), "5678")
    # „noch nicht abgerechnet“ heißt gebucht, aber noch nicht in einer Monatsabrechnung
    assert not any(e.pending or e.errors for e in r.entries)
    assert (c.amount, c.original_amount) == (Decimal("-1019.99"), "-1.100,00 USD")
    s = r.statements[0]
    assert (s.account_iban, s.closing_balance, s.closing_date) == (IBAN, Decimal("-1041.63"), date(2026, 1, 26))
    assert s.closing_derived


def test_pending_bookings_are_taken_out_of_the_available_credit() -> None:
    pending = [*PDF_ROWS[0][:6], "Vorgemerkt", *PDF_ROWS[0][7:]]
    s = read(easybank_pdf([pending, *PDF_ROWS[1:]])).statements[0]
    assert s.closing_balance == Decimal("-1034.53")


def test_nothing_in_a_pdf_is_lost_silently() -> None:
    broken = [*PDF_ROWS[0][:3], "unleserlich", *PDF_ROWS[0][4:]]
    r = read(easybank_pdf([broken, *PDF_ROWS[1:]], extra="Text neben der Tabelle"))
    assert [bool(e.errors) for e in r.entries] == [True, False, False, True]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (easybank_pdf(title="Kontoauszug"), "^$"),
        (easybank_pdf(head=[*PDF_HEAD[:3], "Summe", *PDF_HEAD[4:]]), "Aufbau"),
        (b"%PDF-1.4 kaputt", "^$"),
        (easybank_pdf()[:900], "^$"),
    ],
)
def test_unknown_or_changed_pdf_layouts_are_not_guessed(data: bytes, message: str) -> None:
    with pytest.raises(st.UnknownLayoutError, match=message):
        read(data)


def test_pdf_reader_is_limited_in_time_and_sees_no_secrets(monkeypatch, tmp_path) -> None:  # noqa: ANN001
    from app.domain import pdf_tables

    script = tmp_path / "leser.py"
    script.write_text("import os, json; print(json.dumps([sorted(k for k in os.environ if 'BANKING' in k)]))")
    monkeypatch.setenv("BANKING_GEHEIM", "x")
    monkeypatch.setattr(pdf_tables, "__file__", str(script))
    assert pdf_tables.extract(b"") == [[]]
    script.write_text("while True: pass")
    monkeypatch.setattr(pdf_tables, "TIMEOUT_SECONDS", 1)
    assert pdf_tables.extract(b"") is None


def test_creditor_id_is_read_from_every_format() -> None:
    """Gläubiger-ID der Lastschrift, Grundlage für Regeln (B-C-05)."""
    creditor = "DE98ZZZ09999999999"
    ident = f"<Id><PrvtId><Othr><Id>{creditor}</Id></Othr></PrvtId></Id>"
    camt = camt053([("2026-01-05", "-10.00", "Verein", "Beitrag", "R1")]).decode()
    for data in (
        camt.replace("</Cdtr>", f"{ident}</Cdtr>").encode(),
        # ab Fassung 08 steht die Partei eine Ebene tiefer
        camt.replace("<Cdtr>", "<Cdtr><Pty>").replace("</Cdtr>", f"{ident}</Pty></Cdtr>").encode(),
        MT940.replace(b"?20SVWZ+Einkauf Beispiel?21markt", f"?20CRED+{creditor}?21SVWZ+Einkauf".encode()),
        f"Buchungstag;Gläubiger ID;Name;Betrag\n05.01.2026;{creditor};Verein;-10,00\n".encode(),
    ):
        assert read(data).entries[0].creditor_id == creditor
    assert read(MT940).entries[0].creditor_id is None
    assert bs.creditor_or_none("de98 zzz 0999 9999 999") == creditor and bs.creditor_or_none("nichts") is None
