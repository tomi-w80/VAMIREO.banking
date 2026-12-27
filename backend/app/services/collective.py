"""Sammelbuchungen: eine Buchung mit mehreren Gegenbuchungen verknüpfen (B-U-09).

Die Buchung wird dafür aufgeteilt, je Gegenbuchung ein Teilbetrag. Was übrig bleibt, etwa eine Gebühr, ist ein eigener
Teilbetrag mit eigener Kategorie und zählt in den Auswertungen wie jede andere Einnahme oder Ausgabe.
"""

import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request
from app.core.ids import uuid7
from app.models import Transaction, TransactionPart, Transfer
from app.schemas.transactions import CandidateOut, CollectIn, TransactionOut
from app.services import categories, transactions, transfers

ZERO = Decimal("0.00")
#: Gegenbuchungen dürfen weiter entfernt liegen als bei einzelnen Umbuchungen, etwa eine Monatsabrechnung
DAYS = 45
MAX_CANDIDATES = 300


def candidates(db: Session, principal: Principal, transaction_id: uuid.UUID) -> list[CandidateOut]:
    """Offene Teilbeträge mit umgekehrtem Vorzeichen auf anderen Konten, die zeitlich nächsten zuerst."""
    tx, _ = transactions.get_transaction(db, principal, transaction_id, "edit")
    ids = [i for i in transfers.account_ids(db, principal, "edit", active=True) if i != tx.account_id]
    window = timedelta(days=DAYS)
    rows = db.execute(
        select(TransactionPart, Transaction)
        .join(Transaction, Transaction.id == TransactionPart.transaction_id)
        .where(
            Transaction.account_id.in_(ids),
            Transaction.pending.is_(False),
            TransactionPart.transfer_id.is_(None),
            TransactionPart.amount > 0 if tx.amount < 0 else TransactionPart.amount < 0,
            Transaction.booking_date.between(tx.booking_date - window, tx.booking_date + window),
        )
        .order_by(func.abs(Transaction.booking_date - tx.booking_date), Transaction.id)
        .limit(MAX_CANDIDATES)
    ).tuples()
    return [
        CandidateOut(
            part_id=p.id,
            transaction_id=t.id,
            account_id=t.account_id,
            booking_date=t.booking_date,
            name=t.display_name or t.counterparty_name,
            purpose=t.purpose,
            amount=p.amount,
        )
        for p, t in rows
    ]


def collect(db: Session, principal: Principal, transaction_id: uuid.UUID, data: CollectIn) -> TransactionOut:
    transfers.lock(db)
    tx, _ = transactions.writable(db, principal, transaction_id, data.version)
    if tx.pending:
        raise bad_request("Der Umsatz ist erst vorgemerkt. Als Umbuchung lässt er sich führen, sobald er gebucht ist.")
    part = _whole(db, principal, tx)
    categories.assignable(db, data.rest_category_id, part.category_id)
    counters = []
    for part_id in dict.fromkeys(data.part_ids):
        other, other_tx = transfers.editable_part(db, principal, part_id)
        transfers.forget_unseen(db, other_tx, other, principal)
        if other.transfer_id or other_tx.pending:
            raise bad_request("Eine Gegenbuchung ist nicht mehr offen. Bitte laden Sie die Auswahl neu.", code="stale")
        if other_tx.account_id == tx.account_id or (other.amount < 0) == (tx.amount < 0):
            raise bad_request("Gegenbuchungen liegen auf anderen Konten und haben das umgekehrte Vorzeichen.")
        counters.append((other, other_tx))
    if len(counters) == 1 and counters[0][0].amount == -tx.amount:
        raise bad_request("Das ist eine einzelne Umbuchung. Bitte führen Sie die Buchung als Umbuchung.")
    transfers.release(db, tx, part, reject=False, editable=transfers.account_ids(db, principal, "edit"))
    rest = tx.amount + sum((p.amount for p, _ in counters), ZERO)
    tx.parts.remove(part)
    db.flush()
    parts = [TransactionPart(id=uuid7(), position=n, amount=-p.amount) for n, (p, _) in enumerate(counters, start=1)]
    tx.parts.extend(parts)
    if rest:
        # Die Kategorie der Buchung geht auf die Differenz über, wenn keine andere gewählt ist
        own = TransactionPart(id=uuid7(), position=len(parts) + 1, amount=rest, note=data.rest_note)
        transactions.set_category(own, data.rest_category_id or part.category_id)
        tx.parts.append(own)
    db.flush()
    for new, counter in zip(parts, counters, strict=True):
        transfers.join(db, tx, new, counter, "manual")
    transactions.record(db, principal, "assigned", tx, parts=len(tx.parts))
    db.commit()
    db.refresh(tx, ["parts"])
    return transactions.one_out(db, principal, tx)


def _whole(db: Session, principal: Principal, tx: Transaction) -> TransactionPart:
    """Der einzige Teilbetrag, noch ohne vorhandene Gegenbuchung."""
    if len(tx.parts) > 1:
        raise bad_request("Die Buchung ist schon aufgeteilt. Bitte heben Sie die Aufteilung zuerst auf.")
    part = tx.parts[0]
    transfers.forget_unseen(db, tx, part, principal)
    if part.transfer_id:
        transfer = db.get_one(Transfer, part.transfer_id)
        others = db.scalar(
            select(func.count()).where(TransactionPart.transfer_id == transfer.id, TransactionPart.id != part.id)
        )
        if others:
            raise bad_request("Die Buchung ist schon als Umbuchung verknüpft. Bitte heben Sie diese zuerst auf.")
    return part
