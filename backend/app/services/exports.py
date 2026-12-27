"""Export von Umsätzen und Auswertungen (B-A-05). CSV und PDF entstehen aus demselben Dokument.

Die Daten kommen aus den Diensten der Oberfläche und enthalten deshalb nur, was die Person sehen darf.
"""

import codecs
import csv
import io
import uuid
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from itertools import chain
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.models import Category, Transaction
from app.schemas.reports import BudgetList, Cashflow, CategoryReport, CategorySum, Report, ReportAccount, Wealth
from app.services import transactions, transfers

Cell = str | date | Decimal | int | None
MONTHS = (
    "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
    "Dezember",
)  # fmt: skip


@dataclass
class Table:
    columns: list[str]
    rows: list[list[Cell]]
    # Zeilen mit Hervorhebung (Summen, Hauptkategorien) und eingerückte Zeilen
    strong: set[int] = field(default_factory=set)
    indent: set[int] = field(default_factory=set)
    title: str | None = None


@dataclass
class Chart:
    """Balken je Beschriftung oder Linie; ``uncertain``: Punkte ohne vollständig gesicherte Daten."""

    kind: Literal["columns", "bars", "line"]
    labels: list[str]
    series: list[tuple[str, list[Decimal | None]]]
    uncertain: list[bool] = field(default_factory=list)


@dataclass
class Document:
    title: str
    period: str
    accounts: list[ReportAccount]
    tables: list[Table]
    chart: Chart | None = None
    notes: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------------------- CSV


def _text(value: str) -> str:
    """Tabellenprogramme führen Texte mit diesen Anfängen als Formel aus; ein Apostroph verhindert das."""
    value = " ".join(value.split())
    return f"'{value}" if value[:1] in ("=", "+", "-", "@") else value


def german(value: Decimal, sign: bool = False) -> str:
    text = f"{value:+,.2f}" if sign else f"{value:,.2f}"
    return text.translate(str.maketrans(",.", ".,"))


def _csv_cell(value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return f"{value:%d.%m.%Y}"
    if isinstance(value, Decimal):
        return f"{value:.2f}".replace(".", ",")
    return _text(value) if isinstance(value, str) else str(value)


def _csv(rows: Iterable[Sequence[Cell]]) -> bytes:
    """Semikolon und Komma als Dezimalzeichen: So öffnen deutsche Tabellenprogramme die Datei richtig."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    for row in rows:
        writer.writerow([_csv_cell(c) for c in row])
    return out.getvalue().encode()


def to_csv(doc: Document) -> bytes:
    rows: list[Sequence[Cell]] = []
    for t in doc.tables:
        rows += [t.columns, *t.rows, []]
    rows += [[doc.title, doc.period], ["Konten", ", ".join(a.name for a in doc.accounts)]]
    rows += [[n] for n in doc.notes]
    return codecs.BOM_UTF8 + _csv(rows)


def transactions_csv(db: Session, principal: Principal, wanted: transactions.Filter) -> Iterator[bytes]:
    """Je Teilbetrag eine Zeile, damit die Summe der Beträge auch bei aufgeteilten Buchungen stimmt.

    Blockweise: Bei großen Beständen dauert der Abruf länger, als der Proxy auf eine Antwort wartet (B-X-07).
    Der erste Block entsteht sofort, damit ein unzulässiger Filter noch vor Beginn der Antwort abgelehnt wird.
    """
    blocks = transactions.select_all(db, principal, wanted)
    first = next(blocks, [])
    return _transaction_rows(db, principal, chain([first], blocks))


def _transaction_rows(db: Session, principal: Principal, blocks: Iterable[list[Transaction]]) -> Iterator[bytes]:
    names = {a.id: a.name for a in transfers.accounts(db, principal)}
    categories = {c.id: c for c in db.scalars(select(Category))}

    def category(category_id: uuid.UUID | None) -> tuple[str | None, str | None]:
        c = categories.get(category_id) if category_id else None
        if c is None:
            return None, None
        return (categories[c.parent_id].name, c.name) if c.parent_id else (c.name, None)

    yield codecs.BOM_UTF8
    rows: list[Sequence[Cell]] = [
        [
            "Buchungstag", "Wertstellung", "Konto", "Name", "Gegenseite", "IBAN der Gegenseite", "Verwendungszweck",
            "Buchungstext", "Betrag in EUR", "Hauptkategorie", "Unterkategorie", "Umbuchung mit", "Notiz",
            "Schlagwörter", "Status",
        ]
    ]  # fmt: skip
    for block in blocks:
        for t in transactions.to_out(db, principal, block):
            for p in t.parts:
                notes = " · ".join(n for n in (t.note, p.note) if n)
                rows.append(
                    [
                        t.booking_date, t.value_date, names[t.account_id], t.display_name, t.counterparty_name,
                        t.counterparty_iban, t.purpose, t.booking_text, p.amount, *category(p.category_id),
                        p.transfer.account_name if p.transfer else None, notes or None, ", ".join(t.tags) or None,
                        "vorgemerkt" if t.pending else "gebucht",
                    ]
                )  # fmt: skip
        yield _csv(rows)
        rows = []
    yield _csv(rows)


# ------------------------------------------------------------------------------------------------- Auswertungen


def _period(start: date, end: date) -> str:
    return f"{start:%d.%m.%Y} bis {end:%d.%m.%Y}"


def month_name(day: date, short: bool = False) -> str:
    return f"{MONTHS[day.month - 1][:3]} {day:%y}" if short else f"{MONTHS[day.month - 1]} {day.year}"


def _document(report: Report, title: str, tables: list[Table], chart: Chart | None, notes: list[str]) -> Document:
    return Document(title, _period(report.date_from, report.date_to), report.accounts, tables, chart, notes)


RULE = "Umbuchungen zwischen den einbezogenen Konten und vorgemerkte Umsätze sind nicht enthalten."


def cashflow(r: Cashflow) -> Document:
    monthly = r.unit == "month"
    rows: list[list[Cell]] = [
        [month_name(p.date_from) if monthly else str(p.date_from.year), p.income, p.expense, p.balance]
        for p in r.periods
    ]
    rows.append(["Gesamt", r.total.income, r.total.expense, r.total.balance])
    c = r.comparison
    compared: list[list[Cell]] = [
        [_period(f.date_from, f.date_to), f.income, f.expense, f.balance] for f in (c.current, c.previous)
    ]
    compared.append(
        [
            "Veränderung",
            c.current.income - c.previous.income,
            c.current.expense - c.previous.expense,
            c.current.balance - c.previous.balance,
        ]
    )
    head = ["Einnahmen in EUR", "Ausgaben in EUR", "Differenz in EUR"]
    notes = [RULE]
    if r.unassigned:
        notes.append(f"Darin ohne Kategorie: {r.unassigned} {'Buchung' if r.unassigned == 1 else 'Buchungen'}.")
    if c.incomplete:
        names = ", ".join(a.name for a in r.accounts if a.id in c.incomplete)
        notes.append(f"Im Vorzeitraum fehlen Daten von: {names}.")
    return _document(
        r,
        "Einnahmen und Ausgaben",
        [
            Table(["Monat" if monthly else "Jahr", *head], rows, strong={len(rows) - 1}),
            Table(["Zeitraum", *head], compared, strong={2}, title="Vergleich zum Vorzeitraum"),
        ],
        Chart(
            "columns",
            [month_name(p.date_from, True) if monthly else str(p.date_from.year) for p in r.periods],
            [("Einnahmen", [p.income for p in r.periods]), ("Ausgaben", [-p.expense for p in r.periods])],
        ),
        notes,
    )


def by_category(r: CategoryReport) -> Document:
    outgoing = r.direction == "out"
    rows: list[list[Cell]] = []
    strong, indent = set(), set()

    def add(s: CategorySum, name: str) -> None:
        share = f"{abs(s.amount / r.total * 100):.1f} %".replace(".", ",") if r.total else ""
        rows.append([name, s.amount, share, s.previous, s.opposite, s.transactions])

    for main in r.rows:
        strong.add(len(rows))
        add(main, main.name)
        for child in main.children:
            indent.add(len(rows))
            add(child, child.name)
    strong.add(len(rows))
    rows.append(["Gesamt", r.total, "", r.previous_total, None, None])
    side = "Ausgaben" if outgoing else "Einnahmen"
    columns = [
        "Kategorie", f"{side} in EUR", "Anteil", "Vorzeitraum in EUR",
        f"{'Eingänge' if outgoing else 'Ausgänge'} in EUR", "Buchungen",
    ]  # fmt: skip
    top = r.rows[:12]
    return _document(
        r,
        f"{side} nach Kategorien",
        [Table(columns, rows, strong, indent)],
        Chart("bars", [s.name for s in top], [(side, [abs(s.amount) for s in top])]) if top else None,
        [RULE, f"Vorzeitraum: {_period(r.compare_from, r.compare_to)}."],
    )


def wealth(r: Wealth) -> Document:
    names = {a.id: a.name for a in r.accounts}
    rows: list[list[Cell]] = [
        [p.day, p.total, ", ".join(names[i] for i in p.uncertain) or None] for p in r.points
    ]  # fmt: skip
    accounts: list[list[Cell]] = []
    for s in r.series:
        known = [v for v in s.values if v is not None]
        if known:
            accounts.append([names[s.account_id], known[0], known[-1], known[-1] - known[0]])
    return _document(
        r,
        "Vermögensverlauf",
        [
            Table(["Konto", "Beginn in EUR", "Ende in EUR", "Veränderung in EUR"], accounts, title="Je Konto"),
            Table(["Tag", "Gesamtsaldo in EUR", "Ohne gesicherte Daten"], rows, title="Gesamtsaldo"),
        ],
        Chart(
            "line",
            [f"{p.day:%d.%m.%y}" for p in r.points],
            [("Gesamtsaldo", [p.total for p in r.points])],
            [bool(p.uncertain) for p in r.points],
        ),
        ["Gestrichelte Abschnitte: Für mindestens ein Konto fehlen gesicherte Daten."],
    )


def budgets(r: BudgetList, names: dict[uuid.UUID, str]) -> Document:
    items = sorted(r.items, key=lambda i: names[i.category_id].lower())
    rows: list[list[Cell]] = [
        [names[i.category_id], i.amount, i.spent, i.remaining, "überschritten" if i.exceeded else "eingehalten"]
        for i in items
    ]
    rows.append(["Gesamt", r.total, r.total_spent, r.total - r.total_spent, None])
    columns = ["Kategorie", "Budget in EUR", "Ausgegeben in EUR", "Übrig in EUR", "Stand"]
    return Document(
        "Budgets des Haushalts" if r.household else "Eigene Budgets",
        month_name(r.month),
        r.accounts,
        [Table(columns, rows, strong={len(rows) - 1})],
        None,
        [
            RULE,
            "Erstattungen mindern die Ausgaben. Unterkategorien zählen in der Summe nicht doppelt, wenn ihre "
            "Hauptkategorie ein eigenes Budget hat.",
        ],
    )
