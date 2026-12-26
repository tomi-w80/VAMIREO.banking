"""Kontoauszüge lesen: Formate, Zahlen, Schutz vor schädlichen Dateien (B-I-02, B-I-10, B-I-40 bis B-I-45)."""

import io
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from app.domain import bank_statements as bs
from app.domain import statement_files as sf
from app.domain import statement_tables as st
from tests.statements import EASYBANK_ROWS, IBAN, MT940, camt053, easybank_xlsx, volksbank_csv


def read(data: bytes, mapping=None):  # noqa: ANN001, ANN201
    kind = sf.detect(data)
    return st.parse_table(kind, data, mapping or {}) if kind in ("csv", "xlsx") else bs.parse(data, kind)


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
    assert a.booking_date and a.value_date and {a.booking_date, a.value_date} == {date(2026, 1, 3), date(2026, 1, 5)}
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
