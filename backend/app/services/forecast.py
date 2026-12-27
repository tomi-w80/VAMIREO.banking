"""Wiederkehrende Zahlungen und voraussichtlicher Kontostand (B-A-07). Immer eine Prognose, nie ein Kontostand."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, noload, selectinload

from app.authz.principal import Principal
from app.core.time import berlin_today
from app.domain import recurring as rules
from app.models import Account, HiddenRecurring, Transaction, Transfer
from app.schemas.reports import Forecast, ForecastAccount, ForecastEvent, ForecastPoint, Recurring
from app.services import reports

ZERO = reports.ZERO


def _group(tx: Transaction) -> str | None:
    side = "in" if tx.amount > 0 else "out"
    text = rules.group_text(tx.counterparty_name or "") or rules.group_text(tx.display_name or tx.purpose or "")
    who = f"m:{tx.mandate_reference}:{tx.creditor_id}" if tx.mandate_reference else text
    return f"{tx.account_id}|{side}|{who}" if who else None


def _detect(db: Session, principal: Principal, accounts: Sequence[Account]) -> list[tuple[Recurring, uuid.UUID | None]]:
    """Reihen mit dem Gegenkonto, falls es Umbuchungen zwischen einbezogenen Konten sind."""
    today, ids = berlin_today(), [a.id for a in accounts]
    txs = db.scalars(
        select(Transaction)
        .where(
            Transaction.account_id.in_(ids),
            Transaction.pending.is_(False),
            Transaction.booking_date > today - timedelta(days=rules.LOOKBACK),
        )
        .options(noload(Transaction.receipts))
    )
    items = [rules.Item(t.booking_date, t.amount, g, t) for t in txs if (g := _group(t))]
    found = rules.detect(items, today)
    hidden = set(db.scalars(select(HiddenRecurring.key).where(HiddenRecurring.user_id == principal.user.id)))
    latest = [s.items[-1].ref for s in found]
    # Teilbeträge nur für die gezeigten Buchungen; für alle wäre es bei großen Beständen zu langsam (B-X-07)
    needed = select(Transaction).where(Transaction.id.in_([t.id for t in latest]))
    db.scalars(needed.options(selectinload(Transaction.parts))).all()
    linked = {p.transfer_id for t in latest for p in t.parts if p.transfer_id}
    transfers = {
        t.id: t
        for t in db.scalars(select(Transfer).where(Transfer.id.in_(linked)))
        if t.out_account_id in ids and t.in_account_id in ids
    }
    out: list[tuple[Recurring, uuid.UUID | None]] = []
    for series, tx in zip(found, latest, strict=True):
        transfer = transfers.get(tx.parts[0].transfer_id) if len(tx.parts) == 1 else None
        counter = None
        if transfer:
            counter = transfer.in_account_id if tx.amount < 0 else transfer.out_account_id
        out.append(
            (
                Recurring(
                    key=series.key,
                    account_id=tx.account_id,
                    name=tx.display_name or tx.counterparty_name or tx.purpose or tx.booking_text or "Zahlung",
                    category_id=tx.parts[0].category_id if len(tx.parts) == 1 else None,
                    interval=series.interval.key,
                    amount=series.amount,
                    last_date=series.items[-1].day,
                    next_date=series.next_day,
                    count=len(series.items),
                    neutral=counter is not None,
                    hidden=series.key in hidden,
                ),
                counter,
            )
        )
    # Umbuchungen erscheinen einmal: der Abgang genügt, der Zugang folgt daraus
    outgoing = {(r.account_id, counter) for r, counter in out if counter and r.amount < 0}
    return [(r, c) for r, c in out if not (c and r.amount > 0 and (c, r.account_id) in outgoing)]


def forecast(db: Session, principal: Principal, wanted: Sequence[uuid.UUID], weeks: int) -> Forecast:
    accounts = reports.choose(db, principal, wanted, archived=False)
    today = berlin_today()
    until = today + timedelta(weeks=weeks)
    found = _detect(db, principal, accounts)
    start = {i: v[0] for i, v in reports.balances(db, accounts, [today]).items()}
    changes: dict[uuid.UUID, dict[date, Decimal]] = {a.id: defaultdict(lambda: ZERO) for a in accounts}
    events = []
    for r, counter in found:
        if r.hidden:
            continue
        for due in _due(r, until):
            # Überfälliges wird für morgen angenommen
            day = max(due, today + timedelta(days=1))
            events.append(
                ForecastEvent(
                    day=day, key=r.key, name=r.name, account_id=r.account_id, amount=r.amount, neutral=r.neutral
                )
            )
            changes[r.account_id][day] += r.amount
            if counter:
                changes[counter][day] -= r.amount
    days = [today + timedelta(days=n) for n in range((until - today).days + 1)]
    by_account, totals = [], [ZERO] * len(days)
    for a in accounts:
        balance, lowest, lowest_day = start[a.id], start[a.id], today
        for n, day in enumerate(days):
            balance += changes[a.id].get(day, ZERO)
            totals[n] += balance
            if balance < lowest:
                lowest, lowest_day = balance, day
        by_account.append(
            ForecastAccount(
                account_id=a.id, balance=start[a.id], end=balance, lowest=lowest, lowest_day=lowest_day
            )
        )  # fmt: skip
    points = [ForecastPoint(day=d, total=t) for d, t in zip(days, totals, strict=True)]
    return Forecast(
        accounts=reports.accounts_out(accounts),
        date_from=today,
        date_to=until,
        weeks=weeks,
        start=points[0].total,
        end=points[-1].total,
        lowest=min(points, key=lambda p: (p.total, p.day)),
        points=points,
        events=sorted(events, key=lambda e: (e.day, e.name)),
        by_account=by_account,
        recurring=[r for r, _ in found],
    )


def _due(r: Recurring, until: date) -> list[date]:
    interval = next(i for i in rules.INTERVALS if i.key == r.interval)
    return rules.Series(r.key, interval, r.amount, (), r.next_date).due(until)


def hide(db: Session, principal: Principal, key: str, hidden: bool) -> None:
    if hidden:
        db.execute(insert(HiddenRecurring).values(user_id=principal.user.id, key=key).on_conflict_do_nothing())
    else:
        h = HiddenRecurring
        db.execute(delete(h).where(h.user_id == principal.user.id, h.key == key))
    db.commit()
