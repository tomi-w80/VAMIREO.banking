"""Schlagwörter (B-C-09). Sie stehen an der Buchung; eine Liste entsteht immer nur aus den sichtbaren Konten."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.models import Account, Transaction
from app.schemas.transactions import TagOut
from app.services import audit, transfers

MAX = 10


def list_tags(db: Session, principal: Principal) -> list[TagOut]:
    ids = transfers.account_ids(db, principal)
    each = select(func.unnest(Transaction.tags).label("name")).where(Transaction.account_id.in_(ids)).subquery()
    stmt = select(each.c.name, func.count()).group_by(each.c.name).order_by(func.lower(each.c.name), each.c.name)
    return [TagOut(name=name, count=n) for name, n in db.execute(stmt).tuples()]


def known_spelling(db: Session, principal: Principal, wanted: Sequence[str]) -> list[str]:
    """„urlaub 2027“ wird zu „Urlaub 2027“, wenn es das Schlagwort schon gibt."""
    if not wanted:
        return []
    known = {t.name.casefold(): t.name for t in list_tags(db, principal)}
    return [known.get(t.casefold(), t) for t in wanted]


def change(db: Session, principal: Principal, ids: list[uuid.UUID], add: list[str], remove: list[str]) -> int:
    """Schlagwörter für mehrere markierte Buchungen ergänzen oder entfernen."""
    from app.services.transactions import get_transaction, record, require_active

    add = known_spelling(db, principal, add)
    gone = {t.casefold() for t in remove}
    changed = 0
    for tx, account in [get_transaction(db, principal, i, "edit") for i in dict.fromkeys(ids)]:
        require_active(account)
        kept = [t for t in tx.tags if t.casefold() not in gone]
        have = {t.casefold() for t in kept}
        new = kept + [t for t in add if t.casefold() not in have]
        if len(new) > MAX:
            raise bad_request(f"Eine Buchung kann höchstens {MAX} Schlagwörter haben.")
        if new != tx.tags:
            tx.tags = new
            record(db, principal, "updated", tx, changed=["tags"])
            changed += 1
    db.commit()
    return changed


def rename(db: Session, principal: Principal, name: str, new_name: str | None) -> int:
    """Auf allen Konten umbenennen, die die Person bearbeiten darf. Gibt es den neuen Namen schon, entsteht einer."""
    ids = transfers.account_ids(db, principal, "edit", active=True)
    txs = db.scalars(
        select(Transaction)
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.account_id.in_(ids), Transaction.tags.contains([name]))
        .with_for_update(of=Transaction)
    ).all()
    if not txs:
        raise not_found("Dieses Schlagwort gibt es auf Konten, die Sie bearbeiten dürfen, nicht.")
    if new_name and new_name.casefold() != name.casefold():
        new_name = known_spelling(db, principal, [new_name])[0]
    for tx in txs:
        others = [t for t in tx.tags if t != name and t.casefold() != (new_name or "").casefold()]
        tx.tags = [*others, new_name] if new_name else others
    audit.record(db, "tag.renamed" if new_name else "tag.removed", principal.actor, object_type="tag",
                 details={"transactions": len(txs)})  # fmt: skip
    db.commit()
    return len(txs)
