"""Abgerufene Umsätze in ein Konto buchen (B-F-11, B-F-12, B-I-03, B-I-31).

Der Abgleich mit vorhandenen Buchungen ist derselbe wie beim Dateiimport (``imports.classify``). Es gibt keine Vorschau:
Was schon vorhanden ist oder vorhanden sein könnte, wird nicht noch einmal gebucht.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.banking.base import Fetched
from app.core.ids import uuid7
from app.core.time import berlin_today, utcnow
from app.domain import bank_statements as bs
from app.models import Account, BalanceSnapshot, ConnectionAccount, Transaction
from app.services import imports, rules

ZERO = Decimal("0.00")
#: Überlappung zum letzten Abruf: Banken buchen gelegentlich rückwirkend
OVERLAP = timedelta(days=10)
#: So lange nach der Vormerkung gilt ein Umsatz mit gleichem Betrag als ihre endgültige Buchung
PENDING_DAYS = 7


@dataclass
class Booked:
    new: int = 0
    merged: int = 0
    known: int = 0
    pending: int = 0
    #: Schon gebucht, aber mit künftigem Buchungstag; sie folgen mit einem späteren Abruf
    later: int = 0
    unreadable: int = 0
    gap: tuple[date, date] | None = None
    messages: list[str] = field(default_factory=list)


def since(ca: ConnectionAccount, account: Account) -> date | None:
    """Beginn des Abrufs; ``None``: so weit zurück wie möglich (B-F-11)."""
    if ca.synced_until:
        return ca.synced_until - OVERLAP
    # Bei einem schon geführten Konto steckt alles bis zum Anfangssaldo in diesem
    return None if ca.derive_opening else account.opening_date + timedelta(days=1)


def _gap(ca: ConnectionAccount, wanted: date | None, history_days: int | None) -> tuple[date, date] | None:
    if not (wanted and history_days):
        return None
    oldest = berlin_today() - timedelta(days=history_days)
    start = ca.synced_until or wanted
    return (start, oldest - timedelta(days=1)) if start < oldest else None


def _take(waiting: list[Transaction], e: bs.Entry) -> Transaction | None:
    """Vormerkung zu einem Umsatz: gleicher Betrag und zeitliche Nähe, gleiche Gegenseite bevorzugt."""

    def same(tx: Transaction) -> bool:
        a, b = bs.normalize_purpose(tx.counterparty_name), bs.normalize_purpose(e.counterparty_name)
        return bool(a and b) and (a in b or b in a)

    near = [
        tx
        for tx in waiting
        if tx.amount == e.amount and e.booking_date and abs((tx.booking_date - e.booking_date).days) <= PENDING_DAYS
    ]
    hit = min(near, key=lambda t: (not same(t), abs((t.booking_date - e.booking_date).days)), default=None)  # type: ignore[operator]
    if hit:
        waiting.remove(hit)
    return hit


def _values(e: bs.Entry) -> dict[str, object]:
    return {f: getattr(e, f) for f in imports.ORIGINAL}


def book(db: Session, ca: ConnectionAccount, account: Account, fetched: Fetched, user_id: uuid.UUID | None) -> Booked:
    """Umsätze buchen. Der Aufrufer hat das Konto gesperrt und schreibt fest."""
    out = Booked(gap=_gap(ca, since(ca, account), fetched.history_days))
    waiting = list(
        db.scalars(select(Transaction).where(Transaction.account_id == account.id, Transaction.pending.is_(True)))
    )
    entries = [e for e in fetched.booked.entries if e.currency in (None, account.currency)]
    outcomes = imports.classify(db, account, entries)
    ids = [match for action, _, match in outcomes if action == "match"]
    manual = {t.id: t for t in db.scalars(select(Transaction).where(Transaction.id.in_(ids)))}
    fresh: list[Transaction] = []
    for e, (action, _, match) in zip(entries, outcomes, strict=True):
        if action == "error":
            out.unreadable += 1
        elif action == "outside":
            out.later += 1
        elif action == "match" and match:
            tx = manual[match]
            tx.manual_data = {k: str(v) if v is not None else None for k in imports.MANUAL for v in [getattr(tx, k)]}
            _write(tx, e)
            fresh.append(tx)
            out.merged += 1
        elif action == "new":
            tx_or_none = _take(waiting, e)
            if tx_or_none:
                _write(tx_or_none, e)
                tx_or_none.pending = False
                fresh.append(tx_or_none)
            else:
                fresh.append(_add(db, account, e, user_id, pending=False))
            out.new += 1
        else:
            out.known += 1
    fresh += _pending(db, account, fetched.pending, waiting, user_id, out)
    if ca.derive_opening:
        _provisional_opening(account, entries)
    # Zuordnen vor dem ersten Schreiben, damit jede neue Buchung nur einmal geschrieben wird
    rules.assign_new(db, fresh)
    ca.synced_until = berlin_today()
    ca.history_days = fetched.history_days
    _describe(out)
    return out


def _write(tx: Transaction, e: bs.Entry) -> None:
    for k, v in _values(e).items():
        setattr(tx, k, v)
    tx.source, tx.import_id = "bank", None


def _add(db: Session, account: Account, e: bs.Entry, user_id: uuid.UUID | None, *, pending: bool) -> Transaction:
    tx = Transaction(
        id=uuid7(), account_id=account.id, source="bank", pending=pending, created_by=user_id, **_values(e)
    )
    db.add(tx)
    return tx


def _pending(
    db: Session,
    account: Account,
    entries: Iterable[bs.Entry],
    waiting: list[Transaction],
    user_id: uuid.UUID | None,
    out: Booked,
) -> list[Transaction]:
    """Vorgemerkte Umsätze erneuern. Was die Bank nicht mehr meldet, entfällt."""
    fresh = []
    for e in entries:
        if e.errors or e.amount is None:
            continue
        e.booking_date = e.booking_date or e.value_date or berlin_today()
        # Eine Vormerkung hat noch keine verlässliche Bankreferenz
        e.bank_reference = None
        out.pending += 1
        if tx := _take(waiting, e):
            _write(tx, e)
        else:
            fresh.append(_add(db, account, e, user_id, pending=True))
    drop_pending(db, account.id, [t.id for t in waiting])
    return fresh


def drop_pending(db: Session, account_id: uuid.UUID, only: list[uuid.UUID] | None = None) -> None:
    stmt = delete(Transaction).where(Transaction.account_id == account_id, Transaction.pending.is_(True))
    if only is not None:
        if not only:
            return
        stmt = stmt.where(Transaction.id.in_(only))
    db.execute(stmt.execution_options(synchronize_session=False))


def _provisional_opening(account: Account, entries: list[bs.Entry]) -> None:
    """Vor den ersten Umsatz legen; der Betrag folgt mit dem Saldo der Bank."""
    days = [e.booking_date for e in entries if e.booking_date and not e.errors]
    if days:
        account.opening_date = min(account.opening_date, min(days) - timedelta(days=1))


def _describe(out: Booked) -> None:
    def count(n: int, one: str, many: str) -> None:
        if n:
            out.messages.append(one if n == 1 else many.format(n))

    count(out.unreadable, "1 Umsatz war nicht lesbar.", "{} Umsätze waren nicht lesbar.")
    count(out.later, "1 Umsatz hat einen künftigen Buchungstag und folgt später.",
          "{} Umsätze haben einen künftigen Buchungstag und folgen später.")  # fmt: skip
    if out.gap:
        out.messages.append(
            f"Für {out.gap[0]:%d.%m.%Y} bis {out.gap[1]:%d.%m.%Y} liefert die Bank keine Umsätze mehr. "
            "Bitte prüfen Sie, ob dort Buchungen fehlen."
        )


def computed_balance(db: Session, account: Account, day: date) -> Decimal:
    total = db.scalar(
        select(func.sum(Transaction.amount)).where(
            Transaction.account_id == account.id,
            Transaction.pending.is_(False),
            Transaction.booking_date > account.opening_date,
            Transaction.booking_date <= day,
        )
    )
    return account.opening_balance + (total or ZERO)


def statement_balance(fetched: Fetched) -> tuple[Decimal, date] | None:
    """Letzter Schlusssaldo der Umsätze, falls die Bank keinen Saldo einzeln meldet."""
    closing = [(s.closing_date, s.closing_balance) for s in fetched.booked.statements]
    known = [(d, b) for d, b in closing if d and b is not None]
    if not known:
        return None
    day, value = max(known, key=lambda x: x[0])
    return value, day


def store_balance(db: Session, ca: ConnectionAccount, account: Account, value: Decimal, day: date) -> Decimal | None:
    """Saldo der Bank festhalten, je Tag den letzten. Gibt die Abweichung zurück; ``None``: nicht vergleichbar."""
    if ca.derive_opening:
        if not db.scalar(
            select(func.count()).where(Transaction.account_id == account.id, Transaction.pending.is_(False))
        ):
            account.opening_date = day - timedelta(days=1)
        account.opening_date = min(account.opening_date, day)
        account.opening_balance = ZERO
        account.opening_balance = value - computed_balance(db, account, day)
        ca.derive_opening = False
    db.execute(
        delete(BalanceSnapshot).where(BalanceSnapshot.account_id == account.id, BalanceSnapshot.balance_date == day)
    )
    db.add(BalanceSnapshot(account_id=account.id, amount=value, balance_date=day, reported_at=utcnow()))
    db.flush()
    if not ca.can_transactions or day < account.opening_date:
        return None
    return value - computed_balance(db, account, day)
