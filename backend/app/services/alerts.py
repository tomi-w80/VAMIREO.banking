"""Einstellbare Hinweise (B-N-02, B-I-07): Kontostand, hohe Abbuchung, Budget, überfälliger Auszug.

Geprüft wird je Person mit ihren aktuellen Rechten. Zu einem Konto, das sie nicht mehr sieht, kommt kein Hinweis.
"""

import logging
import uuid
from datetime import timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404
from app.authz.principal import Principal, load_principal
from app.core.time import berlin_today, utcnow
from app.domain.periods import month_start
from app.models import (
    Account,
    AccountAlert,
    Budget,
    NotificationPreference,
    Transaction,
    TransactionPart,
    User,
)
from app.schemas.reports import AccountAlertIn, AccountAlertOut
from app.services import budgets, notices, reports, transfers
from app.services.transactions import transfer_within

log = logging.getLogger(__name__)
#: Ältere Buchungen lösen keinen Hinweis aus, auch wenn sie erst jetzt importiert werden
RECENT = timedelta(days=14)


def get_alert(db: Session, principal: Principal, account_id: uuid.UUID) -> AccountAlertOut:
    account_or_404(db, principal, account_id)
    row = db.get(AccountAlert, (principal.user.id, account_id))
    return AccountAlertOut(
        balance_below=row.balance_below if row else None, statement_days=row.statement_days if row else None
    )


def set_alert(db: Session, principal: Principal, account_id: uuid.UUID, data: AccountAlertIn) -> AccountAlertOut:
    account_or_404(db, principal, account_id)
    row = db.get(AccountAlert, (principal.user.id, account_id))
    if data.balance_below is None and data.statement_days is None:
        if row:
            db.delete(row)
    else:
        if row is None:
            row = AccountAlert(user_id=principal.user.id, account_id=account_id)
            db.add(row)
        if row.balance_below != data.balance_below:
            row.balance_reported = False
        row.balance_below, row.statement_days = data.balance_below, data.statement_days
    db.commit()
    return get_alert(db, principal, account_id)


def check_all(db: Session) -> int:
    """Alle Personen prüfen; ein Fehler bei einer Person hält die übrigen nicht auf."""
    failed = 0
    for user_id in db.scalars(select(User.id).where(User.is_active.is_(True))).all():
        try:
            check_user(db, user_id)
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
            failed += 1
            log.exception("Hinweise konnten nicht geprüft werden", extra={"user_id": str(user_id)})
    return failed


def check_user(db: Session, user_id: uuid.UUID) -> None:
    principal = load_principal(db, db.get_one(User, user_id))
    if not principal.holds("accounts.read"):
        return
    stmt = select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    chosen = {p.type: p for p in db.scalars(stmt)}

    def wanted(kind: str) -> bool:
        return kind not in chosen or chosen[kind].enabled

    visible = transfers.account_ids(db, principal, active=True)
    rows = db.execute(
        select(AccountAlert, Account)
        .join(Account, Account.id == AccountAlert.account_id)
        .where(AccountAlert.user_id == user_id, AccountAlert.account_id.in_(visible))
        .with_for_update(of=AccountAlert)
    ).tuples().all()  # fmt: skip
    if wanted("balance_low"):
        _balances(db, user_id, [r for r in rows if r[0].balance_below is not None])
    if wanted("statement_overdue"):
        _statements(db, user_id, [r for r in rows if r[0].statement_days is not None])
    debit = chosen.get("large_debit")
    if debit and debit.enabled and debit.amount:
        _debits(db, debit, visible)
    if wanted("budget_exceeded"):
        _budgets(db, principal)


def _balances(db: Session, user_id: uuid.UUID, rows: list[tuple[AccountAlert, Account]]) -> None:
    current = reports.balances(db, [a for _, a in rows], [berlin_today()])
    for alert, account in rows:
        low = alert.balance_below is not None and current[account.id][0] < alert.balance_below
        if low and not alert.balance_reported:
            notices.send(db, user_id, "balance_low", f"{account.id}:{utcnow():%Y%m%d%H%M%S}", f"/konten/{account.id}")
        alert.balance_reported = low


def _statements(db: Session, user_id: uuid.UUID, rows: list[tuple[AccountAlert, Account]]) -> None:
    last = reports.data_end(db, [a.id for _, a in rows])
    for alert, account in rows:
        day = last.get(account.id, account.opening_date)
        if alert.statement_days and day + timedelta(days=alert.statement_days) < berlin_today():
            notices.send(db, user_id, "statement_overdue", f"{account.id}:{day}", "/import")


def _debits(db: Session, preference: NotificationPreference, visible: list[uuid.UUID]) -> None:
    """Neue, von Bank oder Datei gemeldete Abgänge. Umbuchungen zwischen sichtbaren Konten sind keine Abbuchung."""
    amount = preference.amount or 0
    own = exists().where(TransactionPart.transaction_id == Transaction.id, transfer_within(visible))
    stmt = select(Transaction.id, Transaction.account_id).where(
        Transaction.account_id.in_(visible),
        Transaction.amount <= -amount,
        Transaction.source != "manual",
        Transaction.pending.is_(False),
        Transaction.booking_date >= berlin_today() - RECENT,
        Transaction.created_at > func.coalesce(preference.since, func.now()),
        ~own,
    )
    for tx_id, account_id in db.execute(stmt).tuples():
        notices.send(db, preference.user_id, "large_debit", str(tx_id), f"/konten/{account_id}")


def _budgets(db: Session, principal: Principal) -> None:
    owner_id = budgets.owner(principal)
    mine = Budget.user_id.is_(None) if owner_id is None else Budget.user_id == owner_id
    if not db.scalar(select(exists().where(mine))):
        return
    month = month_start(berlin_today())
    for category_id in budgets.exceeded(db, principal, month):
        link = f"/auswertungen/budgets?monat={month:%Y-%m}"
        notices.send(db, principal.user.id, "budget_exceeded", f"{category_id}:{month}", link)
