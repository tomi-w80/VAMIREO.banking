"""Buchungen: Liste, manuelle Erfassung und eigene Angaben (B-I-30, B-I-32, B-UI-04)."""

import re
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.models import Account, Transaction
from app.schemas.transactions import (
    OwnData,
    Suggestion,
    TransactionCreate,
    TransactionIn,
    TransactionOut,
    TransactionPage,
)
from app.services import audit

ZERO = Decimal("0.00")


def _like(value: str) -> str:
    return "%" + re.sub(r"([\\%_])", r"\\\1", value) + "%"


def _search(term: str) -> ColumnElement[bool]:
    columns = (
        Transaction.display_name,
        Transaction.counterparty_name,
        Transaction.purpose,
        Transaction.booking_text,
        Transaction.note,
    )
    conditions: list[ColumnElement[bool]] = [c.ilike(_like(term), escape="\\") for c in columns]
    compact = "".join(term.split())
    if len(compact) >= 4:
        conditions.append(Transaction.counterparty_iban.ilike(_like(compact), escape="\\"))
    # „12,50“ findet auch den Betrag, unabhängig vom Vorzeichen
    if m := re.fullmatch(r"[-+]?(\d{1,3}(?:\.\d{3})+|\d{1,12})(?:,(\d{1,2}))?\s*€?", compact):
        amount = Decimal(f"{m[1].replace('.', '')}.{(m[2] or '0').ljust(2, '0')}")
        conditions.append(func.abs(Transaction.amount) == amount)
    return or_(*conditions)


def list_transactions(
    db: Session,
    principal: Principal,
    *,
    account_id: uuid.UUID | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
    direction: str | None,
    import_id: uuid.UUID | None,
    offset: int,
    limit: int,
) -> TransactionPage:
    if account_id:
        ids = [account_or_404(db, principal, account_id)[0].id]
    else:
        ids = [a.id for a, _ in db.execute(visible_accounts(principal)).tuples()]
    where: list[ColumnElement[bool]] = [Transaction.account_id.in_(ids)]
    if q and q.strip():
        where += [_search(word) for word in q.split()[:6]] if "," not in q else [_search(q.strip())]
    if date_from:
        where.append(Transaction.booking_date >= date_from)
    if date_to:
        where.append(Transaction.booking_date <= date_to)
    if direction:
        where.append(Transaction.amount > 0 if direction == "in" else Transaction.amount < 0)
    if import_id:
        where.append(Transaction.import_id == import_id)
    total, sum_in, sum_out = db.execute(
        select(
            func.count(),
            func.sum(Transaction.amount).filter(Transaction.amount > 0),
            func.sum(Transaction.amount).filter(Transaction.amount < 0),
        ).where(*where)
    ).one()
    items = db.scalars(
        select(Transaction)
        .where(*where)
        .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return TransactionPage(
        items=[TransactionOut.model_validate(t) for t in items],
        total=total,
        sum_in=sum_in or ZERO,
        sum_out=sum_out or ZERO,
    )


def suggestions(db: Session, principal: Principal, account_id: uuid.UUID) -> list[Suggestion]:
    """Frühere Gegenseiten dieses Kontos mit ihrem letzten Text, zuletzt verwendete zuerst (B-I-30)."""
    account, _ = account_or_404(db, principal, account_id)
    name = func.coalesce(Transaction.display_name, Transaction.counterparty_name)
    latest = (
        select(name.label("name"), Transaction.purpose, Transaction.booking_date, Transaction.source)
        .where(Transaction.account_id == account.id, name.is_not(None))
        .distinct(name)
        .order_by(name, Transaction.booking_date.desc(), Transaction.id.desc())
        .subquery()
    )
    rows = db.execute(select(latest).order_by(latest.c.booking_date.desc()).limit(50))
    # Texte der Bank enthalten Nummern und Daten; als Vorschlag taugen nur selbst geschriebene
    return [Suggestion(counterparty_name=r.name, purpose=r.purpose if r.source == "manual" else None) for r in rows]


def get_transaction(
    db: Session, principal: Principal, transaction_id: uuid.UUID, minimum: str = "view"
) -> tuple[Transaction, Account]:
    """Buchung mit Prüfung der Freigabe. Buchungen fremder Konten sind nicht vorhanden (B-R-06)."""
    tx = db.get(Transaction, transaction_id)
    if tx is None:
        raise not_found()
    account, _ = account_or_404(db, principal, tx.account_id, minimum)  # type: ignore[arg-type]
    return tx, account


def require_active(account: Account) -> None:
    if account.archived_at is not None:
        raise bad_request("Das Konto ist archiviert. Stellen Sie es wieder her, um Buchungen zu ändern.")


def _writable(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int
) -> tuple[Transaction, Account]:
    tx, account = get_transaction(db, principal, transaction_id, "edit")
    require_active(account)
    if tx.version != version:
        raise conflict(extra={"current_version": tx.version})
    return tx, account


def _audit(db: Session, principal: Principal, action: str, tx: Transaction, **details: object) -> None:
    # Weder Betrag noch Text: Das Protokoll liest auch die Systemadministration (TA-A04)
    audit.record(
        db,
        f"transaction.{action}",
        principal.actor,
        object_type="transaction",
        object_id=tx.id,
        details={"account_id": str(tx.account_id), **details},
    )


def create(db: Session, principal: Principal, data: TransactionCreate) -> TransactionOut:
    account, _ = account_or_404(db, principal, data.account_id, "edit")
    require_active(account)
    tx = Transaction(**data.model_dump(), source="manual", created_by=principal.user.id)
    db.add(tx)
    db.flush()
    _audit(db, principal, "created", tx)
    db.commit()
    return TransactionOut.model_validate(tx)


def _save(db: Session, principal: Principal, tx: Transaction, values: dict[str, object]) -> TransactionOut:
    changed = [k for k, v in values.items() if getattr(tx, k) != v]
    for k in changed:
        setattr(tx, k, values[k])
    if changed:
        db.flush()
        _audit(db, principal, "updated", tx, changed=sorted(changed))
        db.commit()
    return TransactionOut.model_validate(tx)


def update_manual(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int, data: TransactionIn
) -> TransactionOut:
    tx, _ = _writable(db, principal, transaction_id, version)
    if tx.source != "manual":
        raise bad_request("Angaben aus einem Kontoauszug sind unveränderlich. Name und Notiz können Sie ergänzen.")
    return _save(db, principal, tx, data.model_dump())


def update_own(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int, data: OwnData
) -> TransactionOut:
    tx, _ = _writable(db, principal, transaction_id, version)
    return _save(db, principal, tx, {"display_name": data.display_name, "note": data.note})


def delete(db: Session, principal: Principal, transaction_id: uuid.UUID, version: int) -> None:
    tx, _ = _writable(db, principal, transaction_id, version)
    if tx.source != "manual":
        raise bad_request("Importierte Buchungen lassen sich nur mit dem ganzen Import zurücknehmen.")
    _audit(db, principal, "deleted", tx)
    db.delete(tx)
    db.commit()
