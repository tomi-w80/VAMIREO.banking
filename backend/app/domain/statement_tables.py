"""Umsätze aus Tabellen lesen: CSV und Excel mit Spaltenzuordnung je Bank (B-I-10, B-I-11, B-I-40 bis B-I-45).

Aus Excel-Dateien werden nur Werte gelesen, keine Formeln, Makros oder externen Verweise (B-I-02). Zahlen und
Datumswerte behalten bis zur Auswertung ihre Art; so entscheidet nicht die Anzeige in Excel über einen Betrag.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zipfile import BadZipFile

from openpyxl import load_workbook

from app.domain import pdf_tables
from app.domain.bank_statements import (
    CENT,
    MAX_ENTRIES,
    Entry,
    ParseResult,
    Statement,
    StatementFormatError,
    bic_or_none,
    clean,
    creditor_or_none,
    decode,
    iban_or_none,
    money,
)

Cell = str | Decimal | date
MAX_COLUMNS = 100
MAX_ROWS = MAX_ENTRIES + 1000

FIELDS = {
    "booking_date": "Buchungstag",
    "value_date": "Wertstellung bzw. Belegdatum",
    "amount": "Betrag (mit Vorzeichen)",
    "debit": "Betrag Soll (Ausgang)",
    "credit": "Betrag Haben (Eingang)",
    "dc_indicator": "Kennzeichen Soll/Haben",
    "currency": "Währung",
    "counterparty_name": "Name der Gegenseite",
    "counterparty_iban": "IBAN der Gegenseite",
    "counterparty_bic": "BIC der Gegenseite",
    "purpose": "Verwendungszweck",
    "purpose2": "Verwendungszweck (Fortsetzung)",
    "booking_text": "Buchungstext",
    "reference": "Bankreferenz (eindeutig je Umsatz)",
    "end_to_end_id": "Ende-zu-Ende-Referenz",
    "mandate_reference": "Mandatsreferenz",
    "creditor_id": "Gläubiger-ID",
    "status": "Status (gebucht/vorgemerkt)",
    "own_iban": "IBAN des eigenen Kontos",
    "original_amount": "Originalbetrag (Fremdwährung)",
    "card": "Kartennummer (nur letzte vier Stellen)",
}
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "booking_date": ("buchungstag", "buchungsdatum", "buchung", "datum"),
    "value_date": ("valutadatum", "valuta", "wertstellung", "wertstellungsdatum", "wertstellungstag", "wert",
                   "belegdatum", "buchungsdatum2"),
    "amount": ("betrag", "betrageur", "betragineur", "umsatz", "umsatzineur"),
    "debit": ("soll", "sollbetrag", "ausgang"),
    "credit": ("haben", "habenbetrag", "eingang"),
    "currency": ("waehrung", "wahrung", "whrung"),
    "counterparty_name": (
        "beguenstigterzahlungspflichtiger", "namezahlungsbeteiligter", "zahlungsbeteiligter",
        "empfaengerzahlungspflichtiger", "auftraggeberempfaenger", "auftraggeberbeguenstigter", "beguenstigter",
        "empfaenger", "gegenseite", "haendlername", "haendler", "name",
    ),
    "counterparty_iban": ("kontonummeriban", "ibanzahlungsbeteiligter", "ibangegenkonto", "gegenkontoiban", "iban"),
    "counterparty_bic": ("bicswiftcode", "biczahlungsbeteiligter", "bicswiftcodezahlungsbeteiligter", "bic"),
    "purpose": ("verwendungszweck", "verwendungszweck1", "vwz", "beschreibung", "details", "text"),
    "purpose2": ("verwendungszweck2",),
    "booking_text": ("buchungstext", "umsatzart", "vorgang", "typ"),
    "reference": ("referenznummer",),
    "end_to_end_id": ("kundenreferenzendtoend", "endtoendreferenz", "endezuendereferenz", "kundenreferenz"),
    "mandate_reference": ("mandatsreferenz",),
    "creditor_id": ("glaeubigerid", "glaeubigeridentifikationsnummer"),
    "status": ("status", "buchungsstatus", "info"),
    "dc_indicator": ("sollhaben",),
    "own_iban": ("auftragskonto", "ibanauftragskonto"),
    "original_amount": ("originalbetrag", "betraginfremdwaehrung", "fremdwaehrungsbetrag"),
    "card": ("kartennummer",),
}  # fmt: skip
_WEAK = {"name", "datum", "info", "status", "text", "wert", "soll", "haben", "buchung", "typ", "details"}
DEFAULT_PENDING = ("vorgemerkt", "vormerkung", "nicht gebucht", "pending")
DATE_FORMATS = ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y")


class UnknownLayoutError(StatementFormatError):
    """PDF ohne passendes Leseprofil."""


@dataclass
class Table:
    """Eingelesene Tabelle; ``sheets`` sind die Blätter einer Excel-Datei."""

    rows: list[list[Cell]]
    sheet: str | None = None
    sheets: list[str] = field(default_factory=list)
    delimiter: str | None = None


def text(cell: Cell) -> str:
    if isinstance(cell, date):
        return cell.strftime("%d.%m.%Y")
    if isinstance(cell, Decimal):
        return format(cell, "f").replace(".", ",")
    return cell.strip()


def norm_header(value: str) -> str:
    v = value.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return "".join(ch for ch in v if ch.isalnum())


# ------------------------------------------------------------------------------------------------- Einlesen


def _sniff(content: str) -> str:
    """Trennzeichen aus den ersten Zeilen: Vor der Kopfzeile stehen oft Angaben ohne Trennzeichen."""
    lines = [line for line in content.splitlines()[:40] if line.strip()]
    best = max((";", "\t", ","), key=lambda d: max((line.count(d) for line in lines), default=0))
    return best if any(best in line for line in lines) else ";"


def read_csv(data: bytes, delimiter: str | None = None) -> Table:
    content = decode(data)
    sep = delimiter or _sniff(content)
    rows: list[list[Cell]] = []
    try:
        for row in csv.reader(io.StringIO(content, newline=""), delimiter=sep, quotechar='"'):
            rows.append(list(row[:MAX_COLUMNS]))
            if len(rows) > MAX_ROWS:
                raise StatementFormatError(f"Die Datei enthält mehr als {MAX_ENTRIES} Zeilen; bitte aufteilen.")
    except csv.Error as exc:
        raise StatementFormatError(f"Die CSV-Datei ist nicht lesbar ({exc}).") from None
    return Table(rows, delimiter=sep)


def _xlsx_cell(value: Any) -> Cell:
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # repr() liefert die kürzeste eindeutige Schreibweise: 12.1 bleibt 12.1 und wird nicht 12.0999…
        return Decimal(repr(value)) if value == value and abs(value) != float("inf") else ""
    return str(value)


def read_xlsx(data: bytes, sheet: str | None = None) -> Table:
    try:
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, KeyError, ValueError, OSError, SyntaxError, TypeError, AttributeError):
        raise StatementFormatError("Die Excel-Datei ist beschädigt oder hat einen unbekannten Aufbau.") from None
    try:
        names = [ws.title for ws in book.worksheets]
        if not names:
            raise StatementFormatError("Die Excel-Datei enthält kein Tabellenblatt.")
        if sheet and sheet not in names:
            raise StatementFormatError(f"Das Tabellenblatt „{sheet}“ gibt es in dieser Datei nicht.")
        best: Table | None = None
        for name in [sheet] if sheet else names[:10]:
            rows: list[list[Cell]] = []
            try:
                for row in book[name].iter_rows(max_col=MAX_COLUMNS, values_only=True):
                    rows.append([_xlsx_cell(v) for v in row])
                    if len(rows) > MAX_ROWS:
                        raise StatementFormatError(f"Die Datei enthält mehr als {MAX_ENTRIES} Zeilen; bitte aufteilen.")
            except (KeyError, ValueError, SyntaxError, TypeError):
                raise StatementFormatError("Die Excel-Datei ist beschädigt.") from None
            table = Table(rows, sheet=name, sheets=names)
            if best is None:
                best = table
            if header_score(rows)[1] >= 2:
                return table
        assert best is not None
        return best
    finally:
        book.close()


#: Pflichtspalten der „Transaktionsansicht“ der easybank (B-I-23), Schreibweise wie in ``norm_header``
_EASYBANK_PDF = {"referenznummer", "buchungsdatum", "buchungsdatum2", "betrag", "beschreibung", "status", "details"}


def read_pdf(data: bytes) -> Table:
    """Einziges Leseprofil ist die „Transaktionsansicht“ der easybank; andere PDF werden nur abgelegt (B-I-24)."""
    rows = pdf_tables.extract(data)
    if not rows or not any(len(r) == 1 and norm_header(r[0]) == "transaktionsansicht" for r in rows[:5]):
        raise UnknownLayoutError
    found = {norm_header(h) for h in headers_of(list(rows[header_score(list(map(list, rows)))[0] - 1]))}
    if not found >= _EASYBANK_PDF:
        raise UnknownLayoutError(
            "Die PDF-Datei sieht aus wie eine Transaktionsansicht der easybank, ihr Aufbau hat sich aber geändert. "
            "Sie wurde nur abgelegt."
        )
    return Table([list(r) for r in rows])


def read_table(kind: str, data: bytes, mapping: dict[str, Any]) -> Table:
    if kind == "pdf":
        return read_pdf(data)
    if kind == "xlsx":
        return read_xlsx(data, mapping.get("sheet") or None)
    return read_csv(data, mapping.get("delimiter") or None)


# ------------------------------------------------------------------------------------------------- Zuordnung


def header_score(rows: list[list[Cell]]) -> tuple[int, int]:
    """Wahrscheinlichste Kopfzeile (ab 1) und Zahl ihrer bekannten Spalten."""
    known = {s for values in _SYNONYMS.values() for s in values} - _WEAK
    best = (1, 0)
    for index, row in enumerate(rows[:60]):
        cells = [c for c in row if isinstance(c, str) and c.strip()]
        score = sum(norm_header(c) in known for c in cells)
        if len(cells) >= 2 and score > best[1]:
            best = (index + 1, score)
    return best


def headers_of(row: list[Cell]) -> list[str]:
    """Spaltennamen; doppelte Namen erhalten eine Nummer („Buchungsdatum (2)“, B-I-41)."""
    seen: dict[str, int] = {}
    out = []
    for cell in row:
        name = " ".join(text(cell).split())[:100]
        if name:
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                name = f"{name} ({seen[name]})"
        out.append(name)
    return out


def suggest_columns(headers: list[str]) -> dict[str, str]:
    """Zuordnung anhand der Spaltennamen vorschlagen; die Person prüft sie in der Vorschau."""
    normalized: dict[str, str] = {}
    for h in headers:
        if h:
            normalized.setdefault(norm_header(h), h)
    columns: dict[str, str] = {}
    for key, names in _SYNONYMS.items():
        for name in names:
            if name in normalized and normalized[name] not in columns.values():
                columns[key] = normalized[name]
                break
    # Kreditkarte der easybank (B-I-41): zuerst Belegdatum, dann Buchungstag, beide als „Buchungsdatum“ überschrieben.
    # „Beschreibung“ nennt den Händler, „Details“ dessen vollständige Angabe.
    if "buchungsdatum2" in normalized and columns.get("booking_date") == normalized.get("buchungsdatum"):
        columns["booking_date"], columns["value_date"] = normalized["buchungsdatum2"], normalized["buchungsdatum"]
    if columns.get("purpose") == normalized.get("beschreibung", "") and "details" in normalized:
        columns.setdefault("counterparty_name", normalized["beschreibung"])
        columns["purpose"] = normalized["details"]
    if "amount" in columns:
        columns.pop("debit", None)
        columns.pop("credit", None)
    return columns


def _parse_date(cell: Cell, fmt: str) -> date | None:
    if isinstance(cell, date):
        return cell
    value = text(cell)
    for f in DATE_FORMATS if fmt == "auto" else (fmt,):
        try:
            parsed = datetime.strptime(value, f).date()  # noqa: DTZ007 – reines Datum
        except ValueError:
            continue
        return parsed if 1950 <= parsed.year <= 2100 else None
    return None


def parse_amount(cell: Cell, decimal: str = ",") -> Decimal | None:
    """Betrag mit höchstens zwei Nachkommastellen; ``None``, wenn die Schreibweise nicht eindeutig ist."""
    if isinstance(cell, date):
        return None
    if isinstance(cell, Decimal):
        # Excel speichert Beträge als Gleitkommazahl; nur Rundungsreste jenseits von 1/1000 Cent werden geglättet
        rounded = cell.quantize(CENT)
        return rounded if abs(cell - rounded) < Decimal("0.00001") else None
    v = re.sub(r"[\s\u00a0\u202f€]|EUR", "", cell).replace("−", "-").replace("–", "-")
    negative = v.startswith("-") or v.endswith("-")
    v = v.strip("+-")
    group = "." if decimal == "," else ","
    if not re.fullmatch(rf"(\d{{1,3}}({re.escape(group)}\d{{3}})+|\d+)({re.escape(decimal)}\d{{1,2}})?", v):
        return None
    try:
        amount = money(v.replace(group, "").replace(decimal, "."))
    except (InvalidOperation, ValueError):
        return None
    return -amount if negative else amount


def _reference(cell: Cell) -> str | None:
    """Als Zahl gespeicherte lange Nummern hat Excel gekürzt; sie sind nicht eindeutig (B-I-42)."""
    if isinstance(cell, Decimal) and abs(cell) >= Decimal(10) ** 15:
        return None
    if isinstance(cell, str) and re.fullmatch(r"\s*\d+([.,]\d+)?E\+?\d+\s*", cell, re.I):
        return None
    value = text(cell)
    # Lange Nummern bricht das PDF in schmalen Spalten um
    return clean("".join(value.split()) if re.fullmatch(r"[\d\s]+", value) else value, 140)


def _last4(value: str) -> str | None:
    m = re.search(r"(\d{4})\s*$", value)
    return m.group(1) if m else None


_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)")


def _luhn(digits: str) -> bool:
    doubled = (int(d) * (1 + i % 2) for i, d in enumerate(reversed(digits)))
    return sum(n - 9 if n > 9 else n for n in doubled) % 10 == 0


def _hide_card(value: str | None) -> str | None:
    """Vollständige Kartennummern in Texten bis auf die letzten vier Stellen unkenntlich machen (B-I-45)."""

    def mask(m: re.Match[str]) -> str:
        digits = "".join(ch for ch in m.group() if ch.isdigit())
        return f"•••• {digits[-4:]}" if _luhn(digits) else m.group()

    return _CARD.sub(mask, value) if value else value


@dataclass
class TableResult(ParseResult):
    headers: list[str] = field(default_factory=list)
    mapping: dict[str, Any] = field(default_factory=dict)
    sheets: list[str] = field(default_factory=list)
    needs_mapping: bool = False


def parse_table(kind: str, data: bytes, mapping: dict[str, Any]) -> TableResult:
    """Tabelle auswerten. Fehlende Angaben in ``mapping`` werden vorgeschlagen und im Ergebnis zurückgegeben."""
    table = read_table(kind, data, mapping)
    header_row = int(mapping.get("header_row") or header_score(table.rows)[0])
    if not 1 <= header_row <= len(table.rows):
        raise StatementFormatError("Die Kopfzeile liegt außerhalb der Datei.")
    headers = headers_of(table.rows[header_row - 1])
    columns = dict(mapping["columns"]) if mapping.get("columns") else suggest_columns(headers)
    result = TableResult(format=kind, headers=[h for h in headers if h], sheets=table.sheets)
    result.mapping = {
        "sheet": table.sheet,
        "delimiter": table.delimiter,
        "header_row": header_row,
        "columns": columns,
        "date_format": mapping.get("date_format") or "auto",
        "decimal": "." if mapping.get("decimal") == "." else ",",
        "invert": bool(mapping.get("invert")),
        "pending_values": list(mapping.get("pending_values") or DEFAULT_PENDING),
        "debit_values": list(mapping.get("debit_values") or ("S", "Soll")),
    }
    index = {h: i for i, h in enumerate(headers) if h}
    missing = [c for c in columns.values() if c not in index]
    if missing:
        result.needs_mapping = True
        result.warnings.append(
            "Der Aufbau der Datei passt nicht zur Zuordnung. Es fehlen die Spalten: "
            + ", ".join(f"„{c}“" for c in missing)
            + "."
        )
        return result
    if "booking_date" not in columns or not columns.keys() & {"amount", "debit", "credit"}:
        result.needs_mapping = True
        result.warnings.append("Bitte mindestens die Spalten für Buchungstag und Betrag zuordnen.")
        return result
    _read_rows(result, table.rows, index)
    _read_preamble(result, table.rows[: header_row - 1])
    return result


_MONTHS = ("jan", "feb", "mae", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "dez")


def _written_date(cell: Cell) -> date | None:
    """Auch „26 Dez 26“ und „3. März 2026“."""
    m = re.fullmatch(r"(\d{1,2})\.? ([a-zäA-ZÄ]{3,9})\.? (\d{4}|\d{2})", " ".join(text(cell).split()))
    if not m or norm_header(m[2])[:3] not in (*_MONTHS, "mrz"):
        return _parse_date(cell, "auto")
    month = 3 if norm_header(m[2]) == "mrz" else _MONTHS.index(norm_header(m[2])[:3]) + 1
    try:
        return date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), month, int(m[1]))
    except ValueError:
        return None


def _read_preamble(result: TableResult, rows: list[list[Cell]]) -> None:
    """Angaben über der Tabelle: IBAN des Kontos und bei Kreditkarten der Kontostand (B-I-47)."""
    info: dict[str, Cell] = {}
    for row in rows:
        cells = [c for c in row if text(c)]
        if len(cells) == 2:
            info.setdefault(norm_header(text(cells[0])), cells[1])
    stmt = result.statements[0]
    stmt.account_iban = stmt.account_iban or iban_or_none(text(info.get("iban", "")))
    limit, available = (parse_amount(info.get(k, "")) for k in ("kreditrahmen", "verfuegungsrahmen"))
    day = _written_date(info.get("stand", ""))
    if limit is not None and available is not None and day:
        # Vorgemerkte Umsätze mindern den Verfügungsrahmen, sind aber noch nicht gebucht
        pending = sum((e.amount for e in result.entries if e.pending and e.amount), Decimal(0))
        stmt.closing_balance, stmt.closing_date = available - limit - pending, day
        stmt.closing_derived = True


def _read_rows(result: TableResult, rows: list[list[Cell]], index: dict[str, int]) -> None:
    m = result.mapping
    columns: dict[str, str] = m["columns"]
    fmt, dec = m["date_format"], m["decimal"]
    pending_values = [v.casefold() for v in m["pending_values"] if v.strip()]
    debit_values = {v.casefold() for v in m["debit_values"]}
    stmt = Statement()

    def cell(row: list[Cell], key: str) -> Cell:
        i = index[columns[key]] if key in columns else len(row)
        return row[i] if i < len(row) else ""

    def value(row: list[Cell], key: str, limit: int = 140) -> str | None:
        return clean(text(cell(row, key)), limit)

    for line_no, row in enumerate(rows[m["header_row"] :], start=m["header_row"] + 1):
        # Leere Zeilen und die auf jeder Seite wiederholte Kopfzeile überspringen
        if not any(text(c) for c in row) or row == rows[m["header_row"] - 1]:
            continue
        if len(result.entries) >= MAX_ENTRIES:
            raise StatementFormatError(f"Die Datei enthält mehr als {MAX_ENTRIES} Umsätze; bitte aufteilen.")
        e = Entry(position=len(result.entries) + 1)
        e.booking_date = _parse_date(cell(row, "booking_date"), fmt)
        e.value_date = _parse_date(cell(row, "value_date"), fmt)
        if "amount" in columns:
            amount = parse_amount(cell(row, "amount"), dec)
        else:
            debit, credit = (cell(row, k) for k in ("debit", "credit"))
            d, c = parse_amount(debit, dec), parse_amount(credit, dec)
            unreadable = (d is None and text(debit)) or (c is None and text(credit)) or (d is None and c is None)
            amount = None if unreadable else abs(c or Decimal(0)) - abs(d or Decimal(0))
        if amount is not None and (value(row, "dc_indicator") or "").casefold() in debit_values:
            amount = -abs(amount)
        if amount is not None:
            e.amount = (-amount if m["invert"] else amount).quantize(CENT)
        e.currency = {"€": "EUR"}.get(value(row, "currency") or "EUR", (value(row, "currency") or "EUR").upper())
        e.counterparty_name = _hide_card(value(row, "counterparty_name"))
        e.counterparty_iban = iban_or_none(value(row, "counterparty_iban"))
        e.counterparty_bic = bic_or_none(value(row, "counterparty_bic"))
        e.booking_text = _hide_card(value(row, "booking_text"))
        parts = [p for p in (value(row, "purpose", 500), value(row, "purpose2", 500)) if p]
        e.purpose = _hide_card(clean(" ".join(parts))) or e.booking_text
        e.bank_reference = _reference(cell(row, "reference"))
        e2e = value(row, "end_to_end_id")
        e.end_to_end_id = e2e if e2e and e2e.upper() != "NOTPROVIDED" else None
        e.mandate_reference = value(row, "mandate_reference")
        e.creditor_id = creditor_or_none(value(row, "creditor_id"))
        e.original_amount = value(row, "original_amount", 40)
        if amount is not None and parse_amount(e.original_amount or "", dec) == amount:
            e.original_amount = None  # derselbe Betrag in Euro
        e.card_last4 = _last4(text(cell(row, "card")))
        status = (value(row, "status") or "").casefold()
        e.pending = any(v in status for v in pending_values)
        e.own_iban = iban_or_none(value(row, "own_iban"))
        if e.booking_date is None:
            e.errors.append(f"Zeile {line_no}: Buchungstag ist nicht lesbar.")
        if e.amount is None:
            e.errors.append(f"Zeile {line_no}: Betrag ist nicht lesbar.")
        elif e.amount == 0:
            e.errors.append(f"Zeile {line_no}: Betrag 0,00 wird nicht übernommen.")
        if e.currency != "EUR":
            e.errors.append(f"Zeile {line_no}: Währung {e.currency[:10]} wird nicht unterstützt (nur EUR).")
        result.entries.append(e)
        if not e.pending and not e.errors and e.amount is not None:
            stmt.entry_sum += e.amount
            stmt.entry_count += 1
    ibans = {e.own_iban for e in result.entries if e.own_iban}
    if len(ibans) > 1:
        raise StatementFormatError("Die Datei enthält Umsätze mehrerer eigener Konten; bitte je Konto exportieren.")
    stmt.account_iban = ibans.pop() if ibans else None
    result.statements.append(stmt)
