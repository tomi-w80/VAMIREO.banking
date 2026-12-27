"""Auswertungen über die sichtbaren Konten (B-A-01 bis B-A-04).

Gezählt werden immer Teilbeträge gebuchter Umsätze. Eine Umbuchung zählt nicht, wenn beide Konten einbezogen sind
(B-U-05). Einnahmen und Ausgaben richten sich nach dem Vorzeichen, damit jede Zahl der gefilterten Umsatzliste auf den
Cent entspricht (B-UI-03).
"""

import uuid
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, case, func, literal_column, select
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request
from app.core.time import berlin_today, to_berlin
from app.domain import periods
from app.models import (
    Account,
    BalanceSnapshot,
    Category,
    ConnectionAccount,
    StatementImport,
    SyncResult,
    Transaction,
    TransactionPart,
)
from app.schemas.reports import (
    Cashflow,
    CategoryReport,
    CategorySum,
    Comparison,
    Flow,
    ReportAccount,
    Wealth,
    WealthPoint,
    WealthSeries,
)
from app.services import transfers
from app.services.transactions import transfer_within

ZERO = Decimal("0.00")
MAX_YEARS = 50
#: Bis zu so vielen Tagen zeigt der Vermögensverlauf jeden Tag, darüber das Monatsende
DAILY = 92


def choose(db: Session, principal: Principal, wanted: Sequence[uuid.UUID], archived: bool = True) -> list[Account]:
    """Einbezogene Konten. Ohne Auswahl alle, die zum Gesamtsaldo zählen, wie auf der Startseite.

    ``archived``: Archivierte Konten bleiben für vergangene Einnahmen und Ausgaben wichtig, nicht für den Gesamtsaldo.
    """
    if wanted:
        return [account_or_404(db, principal, i)[0] for i in dict.fromkeys(wanted)]
    stmt = visible_accounts(principal).where(Account.include_in_total, Account.simulated.is_(False))
    if not archived:
        stmt = stmt.where(Account.archived_at.is_(None))
    return [a for a, _ in db.execute(stmt.order_by(func.lower(Account.name), Account.id)).tuples()]


def accounts_out(accounts: Iterable[Account]) -> list[ReportAccount]:
    return [
        ReportAccount(
            id=a.id, name=a.name, color=a.color, archived=a.archived_at is not None, simulated=a.simulated
        )
        for a in accounts
    ]  # fmt: skip


def check_period(start: date, end: date) -> None:
    if end < start:
        raise bad_request("Das Ende liegt vor dem Beginn.", {"date_to": "Vor dem Beginn"})
    if start.year < 1970 or end.year - start.year > MAX_YEARS or end.year > berlin_today().year + 10:
        raise bad_request("Dieser Zeitraum ist zu lang.", {"date_from": "Bitte anpassen"})


def counted(ids: Sequence[uuid.UUID], start: date, end: date) -> list[ColumnElement[bool]]:
    """Bedingungen für alles, was in einer Auswertung zählt."""
    return [
        Transaction.account_id.in_(ids),
        Transaction.pending.is_(False),
        Transaction.booking_date.between(start, end),
        ~transfer_within(ids),
    ]


_income = func.coalesce(func.sum(TransactionPart.amount).filter(TransactionPart.amount > 0), ZERO)
_expense = func.coalesce(func.sum(TransactionPart.amount).filter(TransactionPart.amount < 0), ZERO)
_join = Transaction.id == TransactionPart.transaction_id


def _flow(start: date, end: date, income: Decimal, expense: Decimal) -> Flow:
    return Flow(date_from=start, date_to=end, income=income, expense=expense, balance=income + expense)


def flow(db: Session, ids: Sequence[uuid.UUID], start: date, end: date) -> Flow:
    stmt = select(_income, _expense).select_from(TransactionPart).join(Transaction, _join)
    income, expense = db.execute(stmt.where(*counted(ids, start, end))).one()
    return _flow(start, end, income, expense)


def cashflow(
    db: Session, principal: Principal, wanted: Sequence[uuid.UUID], start: date, end: date, unit: str | None = None
) -> Cashflow:
    """Einnahmen und Ausgaben je Monat oder Jahr mit Vergleich zum Vorzeitraum (B-A-01)."""
    check_period(start, end)
    accounts = choose(db, principal, wanted)
    ids = [a.id for a in accounts]
    unit = unit or ("month" if periods.months_between(start, end) <= 24 else "year")
    # Die Einheit steht als Text in der Abfrage, damit GROUP BY denselben Ausdruck enthält; sie stammt nie von außen
    bucket = func.date_trunc(literal_column("'year'" if unit == "year" else "'month'"), Transaction.booking_date)
    stmt = select(bucket, _income, _expense).select_from(TransactionPart).join(Transaction, _join)
    sums = {
        day.date(): (income, expense)
        for day, income, expense in db.execute(stmt.where(*counted(ids, start, end)).group_by(bucket))
    }
    rows = []
    for first, last in periods.buckets(start, end, unit):
        key = first.replace(month=1, day=1) if unit == "year" else first.replace(day=1)
        rows.append(_flow(first, last, *sums.get(key, (ZERO, ZERO))))
    before, until, effective = periods.previous(start, end, berlin_today())
    open_parts = [TransactionPart.category_id.is_(None), ~transfer_within(transfers.account_ids(db, principal))]
    unassigned = db.scalar(
        select(func.count(Transaction.id.distinct()))
        .select_from(TransactionPart)
        .join(Transaction, _join)
        .where(*counted(ids, start, end), *open_parts)
    )
    first_day = _data_start(db, accounts)
    return Cashflow(
        accounts=accounts_out(accounts),
        date_from=start,
        date_to=end,
        unit=unit,
        total=_flow(start, end, sum((r.income for r in rows), ZERO), sum((r.expense for r in rows), ZERO)),
        periods=rows,
        comparison=Comparison(
            current=flow(db, ids, start, effective),
            previous=flow(db, ids, before, until),
            incomplete=[a.id for a in accounts if first_day[a.id] > before],
        ),
        unassigned=unassigned or 0,
    )


# ------------------------------------------------------------------------------------------------- Kategorien


@dataclass
class _Sum:
    amount: Decimal = ZERO
    opposite: Decimal = ZERO
    previous: Decimal = ZERO
    transactions: int = 0

    def __add__(self, o: "_Sum") -> "_Sum":
        return _Sum(
            self.amount + o.amount, self.opposite + o.opposite, self.previous + o.previous,
            self.transactions + o.transactions,
        )  # fmt: skip


def _by_category(
    db: Session, ids: Sequence[uuid.UUID], visible: Sequence[uuid.UUID], start: date, end: date
) -> dict[str, tuple[Decimal, Decimal, int, int]]:
    """Schlüssel → (Einnahmen, Ausgaben, Buchungen mit Einnahmen, Buchungen mit Ausgaben)."""
    is_transfer = case((transfer_within(visible), True), else_=False)
    open_transfer = and_(TransactionPart.category_id.is_(None), is_transfer).label("open_transfer")
    count = func.count(Transaction.id.distinct())
    stmt = (
        select(
            TransactionPart.category_id,
            open_transfer,
            _income,
            _expense,
            count.filter(TransactionPart.amount > 0),
            count.filter(TransactionPart.amount < 0),
        )
        .select_from(TransactionPart)
        .join(Transaction, _join)
        .where(*counted(ids, start, end))
        .group_by(TransactionPart.category_id, open_transfer)
    )
    return {
        str(category) if category else "transfer" if transfer else "none": (income, expense, n_in, n_out)
        for category, transfer, income, expense, n_in, n_out in db.execute(stmt)
    }


def by_category(
    db: Session, principal: Principal, wanted: Sequence[uuid.UUID], start: date, end: date, direction: str
) -> CategoryReport:
    """Summen je Haupt- und Unterkategorie in einer Richtung (B-A-02)."""
    check_period(start, end)
    accounts = choose(db, principal, wanted)
    ids, visible = [a.id for a in accounts], transfers.account_ids(db, principal)
    before, until, _ = periods.previous(start, end, berlin_today())
    now, then = (_by_category(db, ids, visible, *p) for p in ((start, end), (before, until)))
    side, other = (0, 1) if direction == "in" else (1, 0)
    empty: tuple[Decimal, Decimal, int, int] = (ZERO, ZERO, 0, 0)

    def sums(key: str) -> _Sum:
        a, b = now.get(key, empty), then.get(key, empty)
        flows, earlier, count = (a[0], a[1]), (b[0], b[1]), (a[2], a[3])
        return _Sum(flows[side], flows[other], earlier[side], count[side])

    def row(key: str, name: str, s: _Sum, children: Sequence[CategorySum] = (), exact: bool = False) -> CategorySum:
        return CategorySum(
            key=key, name=name, amount=s.amount, opposite=s.opposite, previous=s.previous,
            transactions=s.transactions, children=list(children), exact=exact,
        )  # fmt: skip

    def order(r: CategorySum) -> tuple[Decimal, str]:
        return -abs(r.amount), r.name.lower()

    def used(r: CategorySum) -> bool:
        return bool(r.amount or r.previous)

    categories = list(db.scalars(select(Category)))
    children: dict[uuid.UUID, list[Category]] = defaultdict(list)
    for c in categories:
        if c.parent_id:
            children[c.parent_id].append(c)
    rows = []
    for c in categories:
        if c.parent_id:
            continue
        own = sums(str(c.id))
        below = sorted((row(str(k.id), k.name, sums(str(k.id))) for k in children[c.id]), key=order)
        below = [r for r in below if used(r)]
        total = own
        for k in children[c.id]:
            total += sums(str(k.id))
        if below and (own.amount or own.previous):
            below.append(row(str(c.id), "Ohne Unterkategorie", own, exact=True))
        rows.append(row(str(c.id), c.name, total, below))
    rows = sorted((r for r in rows if used(r)), key=order)
    # Nicht Zugeordnetes steht immer getrennt am Ende (B-A-04)
    for key, name in (("transfer", "Umbuchungen mit nicht einbezogenen Konten"), ("none", "Nicht zugeordnet")):
        r = row(key, name, sums(key))
        if used(r):
            rows.append(r)
    return CategoryReport(
        accounts=accounts_out(accounts),
        date_from=start,
        date_to=end,
        direction=direction,
        total=sum((r.amount for r in rows), ZERO),
        previous_total=sum((r.previous for r in rows), ZERO),
        compare_from=before,
        compare_to=until,
        rows=rows,
    )


# ------------------------------------------------------------------------------------------------- Vermögensverlauf


def _data_start(db: Session, accounts: Sequence[Account]) -> dict[uuid.UUID, date]:
    """Erster Tag mit Daten je Konto: Anfangssaldo oder eine frühere Buchung."""
    stmt = select(Transaction.account_id, func.min(Transaction.booking_date))
    ids = [a.id for a in accounts]
    first = dict(
        db.execute(stmt.where(Transaction.account_id.in_(ids)).group_by(Transaction.account_id)).tuples().all()
    )
    return {a.id: min(a.opening_date, first.get(a.id, a.opening_date)) for a in accounts}


def data_end(db: Session, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, date]:
    """Letzter gesicherter Tag je Konto mit Bankabruf oder Import. Rein von Hand geführte Konten fehlen hier."""
    out: dict[uuid.UUID, date] = {}

    def seen(account_id: uuid.UUID, day: date | None) -> None:
        if day:
            out[account_id] = max(day, out.get(account_id, day))

    links = select(ConnectionAccount).where(ConnectionAccount.account_id.in_(ids))
    for ca in db.scalars(links):
        if ca.account_id and ca.last_success_at:
            seen(ca.account_id, to_berlin(ca.last_success_at).date())
    imports = select(StatementImport.account_id, StatementImport.summary)
    for account_id, summary in db.execute(
        imports.where(StatementImport.account_id.in_(ids), StatementImport.status == "applied")
    ).tuples():
        days = [(summary.get("period") or [None, None])[1]]
        days += [s.get("closing_date") for s in summary.get("statements", [])]
        for day in days:
            seen(account_id, date.fromisoformat(day) if day else None)
    return out


def _gaps(db: Session, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[tuple[date, date]]]:
    """Zeiträume, die kein Abruf abdeckt (B-F-11) und die seitdem auch keine Datei geschlossen hat."""
    stmt = (
        select(ConnectionAccount.account_id, SyncResult.gap_from, SyncResult.gap_to)
        .join(SyncResult, SyncResult.connection_account_id == ConnectionAccount.id)
        .where(ConnectionAccount.account_id.in_(ids), SyncResult.gap_from.is_not(None))
    )
    out: dict[uuid.UUID, list[tuple[date, date]]] = defaultdict(list)
    for account_id, first, last in db.execute(stmt).tuples():
        if account_id and first and last:
            out[account_id].append((first, last))
    if not out:
        return out
    imports = select(StatementImport.account_id, StatementImport.summary)
    imports = imports.where(StatementImport.account_id.in_(list(out)), StatementImport.status == "applied")
    for account_id, summary in db.execute(imports).tuples():
        period = summary.get("period")
        if period:
            a, b = date.fromisoformat(period[0]), date.fromisoformat(period[1])
            out[account_id] = [g for g in out[account_id] if b < g[0] or a > g[1]]
    return out


def balances(db: Session, accounts: Sequence[Account], days: Sequence[date]) -> dict[uuid.UUID, list[Decimal]]:
    """Kontostand am Ende jedes Tages, gerechnet wie auf der Kontenliste (B-K-06).

    Vor dem Tag des Anfangssaldos wird zurückgerechnet: Die Buchungen bis dahin sind in ihm enthalten.
    """
    ids = [a.id for a in accounts]
    stmt = select(Transaction.account_id, Transaction.booking_date, func.sum(Transaction.amount))
    stmt = stmt.where(Transaction.account_id.in_(ids), Transaction.pending.is_(False))
    booked: dict[uuid.UUID, list[tuple[date, Decimal]]] = defaultdict(list)
    stmt = stmt.group_by(Transaction.account_id, Transaction.booking_date)
    for account_id, day, amount in db.execute(stmt.order_by(Transaction.booking_date)).tuples():
        booked[account_id].append((day, amount))
    snapshots = _bank_only(db, [a.id for a in accounts if a.id not in booked])
    out = {}
    for a in accounts:
        if reported := snapshots.get(a.id):
            # Nur der gemeldete Saldo ist bekannt, etwa bei Kreditkarten ohne Umsatzabruf
            known = [d for d, _ in reported]
            found = [bisect_right(known, day) for day in days]
            out[a.id] = [reported[i - 1][1] if i else a.opening_balance for i in found]
            continue
        dates, running = [], [ZERO]
        for day, amount in booked[a.id]:
            dates.append(day)
            running.append(running[-1] + amount)
        base = a.opening_balance - running[bisect_right(dates, a.opening_date)]
        out[a.id] = [base + running[bisect_right(dates, day)] for day in days]
    return out


def _bank_only(db: Session, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[tuple[date, Decimal]]]:
    stmt = (
        select(BalanceSnapshot.account_id, BalanceSnapshot.balance_date, BalanceSnapshot.amount)
        .join(ConnectionAccount, ConnectionAccount.account_id == BalanceSnapshot.account_id)
        .where(BalanceSnapshot.account_id.in_(ids), ConnectionAccount.can_transactions.is_(False))
        .order_by(BalanceSnapshot.balance_date, BalanceSnapshot.reported_at)
    )
    out: dict[uuid.UUID, list[tuple[date, Decimal]]] = defaultdict(list)
    for account_id, day, amount in db.execute(stmt).tuples():
        out[account_id].append((day, amount))
    return out


def wealth(db: Session, principal: Principal, wanted: Sequence[uuid.UUID], start: date, end: date) -> Wealth:
    """Kontostände und Gesamtsaldo im Verlauf; ungesicherte Abschnitte sind gekennzeichnet (B-A-03)."""
    check_period(start, end)
    today = berlin_today()
    if start > today:
        raise bad_request("Der Beginn liegt in der Zukunft.", {"date_from": "In der Zukunft"})
    end = min(end, today)
    accounts = choose(db, principal, wanted, archived=False)
    ids = [a.id for a in accounts]
    daily = (end - start).days < DAILY
    if daily:
        sections = [(d, d) for d in (start + timedelta(days=i) for i in range((end - start).days + 1))]
    else:
        # Erster Punkt ist der Stand am Beginn, danach jedes Monatsende
        sections = [(start, start), *periods.buckets(start, end, "month")]
        if sections[1] == sections[0]:
            sections.pop(0)
    days = [last for _, last in sections]
    first_day, last_day, gaps = _data_start(db, accounts), data_end(db, ids), _gaps(db, ids)
    values = balances(db, accounts, days)

    def state(account_id: uuid.UUID, section: tuple[date, date]) -> str:
        first, last = section
        if last < first_day[account_id]:
            return "missing"
        ended = account_id in last_day and last_day[account_id] < first
        gap = any(a <= last and b >= first for a, b in gaps.get(account_id, ()))
        return "uncertain" if ended or gap else "ok"

    states = {i: [state(i, s) for s in sections] for i in ids}
    series = [
        WealthSeries(
            account_id=i, values=[None if s == "missing" else v for v, s in zip(values[i], states[i], strict=True)]
        )
        for i in ids
    ]
    points = []
    for n, day in enumerate(days):
        known = [s.values[n] for s in series]
        present = [v for v in known if v is not None]
        points.append(
            WealthPoint(
                day=day,
                total=sum(present, ZERO) if present else None,
                uncertain=[i for i in ids if states[i][n] != "ok"],
            )
        )
    return Wealth(
        accounts=accounts_out(accounts),
        date_from=start,
        date_to=end,
        unit="day" if daily else "month",
        points=points,
        series=series,
    )


def spent(db: Session, ids: Sequence[uuid.UUID], start: date, end: date) -> dict[uuid.UUID, Decimal]:
    """Ausgaben abzüglich Erstattungen je Kategorie ohne deren Unterkategorien (B-A-06)."""
    stmt = (
        select(TransactionPart.category_id, func.sum(TransactionPart.amount))
        .join(Transaction, _join)
        .where(*counted(ids, start, end), TransactionPart.category_id.is_not(None))
        .group_by(TransactionPart.category_id)
    )
    return {category: -total for category, total in db.execute(stmt).tuples() if category}
