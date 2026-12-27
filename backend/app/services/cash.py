"""Kassensturz für Bargeldkonten (B-I-34)."""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict
from app.core.ids import uuid7
from app.core.time import berlin_today
from app.models import Account, Transaction
from app.schemas.transactions import CashCountIn, TransactionOut
from app.services import categories, reports, transactions

PURPOSE = "Differenz aus Kassensturz"


def count(db: Session, principal: Principal, account_id: uuid.UUID, data: CashCountIn) -> TransactionOut | None:
    """Differenz zwischen gezähltem und geführtem Bestand buchen; ``None``: Der Bestand stimmt."""
    account, _ = account_or_404(db, principal, account_id, "edit")
    transactions.require_active(account)
    if account.type != "bargeld":
        raise bad_request("Einen Kassensturz gibt es nur für Bargeldkonten.")
    # Zwei gleichzeitige Zählungen dürfen die Differenz nicht doppelt buchen
    db.execute(select(Account.id).where(Account.id == account.id).with_for_update())
    today = berlin_today()
    balance: Decimal = reports.balances(db, [account], [today])[account.id][0]
    if balance != data.expected:
        raise conflict("Der Kontostand hat sich inzwischen geändert. Bitte prüfen Sie die Angaben noch einmal.")
    difference = data.counted - balance
    if not difference:
        return None
    if today <= account.opening_date:
        raise bad_request("Der Anfangssaldo gilt erst ab heute. Bitte ändern Sie ihn direkt in den Kontodaten.")
    categories.assignable(db, data.category_id)
    tx = Transaction(
        id=uuid7(),
        account_id=account.id,
        source="manual",
        booking_date=today,
        amount=difference,
        purpose=PURPOSE,
        adjustment=True,
        created_by=principal.user.id,
    )
    transactions.set_category(tx.parts[0], data.category_id)
    db.add(tx)
    db.flush()
    transactions.record(db, principal, "cash_counted", tx)
    db.commit()
    return transactions.one_out(db, principal, tx)
