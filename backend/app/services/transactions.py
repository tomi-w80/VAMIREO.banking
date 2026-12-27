"""Buchungen: Liste, manuelle Erfassung, eigene Angaben und Zuordnung (B-I-30, B-I-32, B-UI-04, B-C-01, B-C-04).

Schlagwörter siehe ``tags``, Belege ``receipts``, Sammelbuchungen ``collective``.
"""

import re
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import cast

from sqlalchemy import ColumnElement, and_, exists, func, or_, select, tuple_
from sqlalchemy.orm import Session, selectinload

from app.authz.accounts import account_or_404, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.core.ids import uuid7
from app.models import Account, Category, Receipt, Transaction, TransactionPart, Transfer
from app.schemas.transactions import (
    CategorizeOut,
    OwnData,
    PartIn,
    PartOut,
    Suggestion,
    TransactionCreate,
    TransactionIn,
    TransactionOut,
    TransactionPage,
)
from app.services import audit, categories, files, rules, tags, transfers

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
        func.array_to_string(Transaction.tags, " "),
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


@dataclass(frozen=True)
class Filter:
    """Filter der Umsatzliste (B-UI-04). Ohne Konten: alle sichtbaren."""

    account_ids: Sequence[uuid.UUID] = ()
    q: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    direction: str | None = None
    import_id: uuid.UUID | None = None
    category: str | None = None  # Kennung, „none“ oder „transfer“
    exact: bool = False  # nur diese Kategorie, ohne Unterkategorien
    transfer: str | None = None
    pending: bool | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None
    tag: str | None = None
    receipt: bool | None = None


def _conditions(
    db: Session, principal: Principal, f: Filter
) -> tuple[list[ColumnElement[bool]], list[ColumnElement[bool]], ColumnElement[bool]]:
    """Bedingungen an die Buchung, Bedingungen an den Teilbetrag und die Zählregel für die gewählten Konten."""
    visible = transfers.account_ids(db, principal)
    ids = [account_or_404(db, principal, i)[0].id for i in f.account_ids] or visible
    q, amount_min, amount_max = f.q, f.amount_min, f.amount_max
    where: list[ColumnElement[bool]] = [Transaction.account_id.in_(ids)]
    if q and q.strip():
        where += [_search(word) for word in q.split()[:6]] if "," not in q else [_search(q.strip())]
    if f.date_from:
        where.append(Transaction.booking_date >= f.date_from)
    if f.date_to:
        where.append(Transaction.booking_date <= f.date_to)
    if f.pending is not None:
        where.append(Transaction.pending.is_(f.pending))
    if f.import_id:
        where.append(Transaction.import_id == f.import_id)
    if amount_min is not None:
        where.append(func.abs(Transaction.amount) >= amount_min)
    if amount_max is not None:
        where.append(func.abs(Transaction.amount) <= amount_max)
    if f.tag:
        where.append(Transaction.tags.contains([f.tag]))
    if f.receipt is not None:
        has = exists().where(Receipt.transaction_id == Transaction.id)
        where.append(has if f.receipt else ~has)
    # Bedingungen an den Teilbetrag: Summen zählen nur die Teilbeträge, auf die sie zutreffen
    parts = part_conditions(f, visible, ids)
    if f.direction:
        parts.append(TransactionPart.amount > 0 if f.direction == "in" else TransactionPart.amount < 0)
    return where, parts, transfer_within(ids)


def select_all(db: Session, principal: Principal, f: Filter) -> Iterator[list[Transaction]]:
    """Alle gefundenen Buchungen in Blöcken, neueste zuerst (Export)."""
    where, parts, _ = _conditions(db, principal, f)
    if parts:
        where.append(exists().where(TransactionPart.transaction_id == Transaction.id, *parts))
    last: tuple[date, uuid.UUID] | None = None
    while True:
        page = where if last is None else [*where, tuple_(Transaction.booking_date, Transaction.id) < last]
        related = (selectinload(Transaction.parts), selectinload(Transaction.receipts))
        stmt = select(Transaction).where(*page).options(*related)
        block = list(db.scalars(stmt.order_by(Transaction.booking_date.desc(), Transaction.id.desc()).limit(500)))
        if not block:
            return
        last = (block[-1].booking_date, block[-1].id)
        yield block
        for tx in block:
            db.expunge(tx)


def list_transactions(db: Session, principal: Principal, f: Filter, offset: int, limit: int) -> TransactionPage:
    where, parts, neutral = _conditions(db, principal, f)
    of_transaction = TransactionPart.transaction_id == Transaction.id
    # Vorgemerkte Umsätze stehen in der Liste, aber nicht in den Summen (B-F-12)
    booked = Transaction.pending.is_(False)
    total, sum_in, sum_out, excluded = db.execute(
        select(
            func.count(Transaction.id.distinct()),
            func.sum(TransactionPart.amount).filter(TransactionPart.amount > 0, ~neutral, booked),
            func.sum(TransactionPart.amount).filter(TransactionPart.amount < 0, ~neutral, booked),
            func.count(Transaction.id.distinct()).filter(neutral),
        )
        .select_from(Transaction)
        .join(TransactionPart, and_(of_transaction, *parts))
        .where(*where)
    ).one()
    if parts:
        where.append(exists().where(of_transaction, *parts))
    items = db.scalars(
        select(Transaction)
        .where(*where)
        .options(selectinload(Transaction.parts), selectinload(Transaction.receipts))
        .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return TransactionPage(
        items=to_out(db, principal, items.all()),
        total=total,
        sum_in=sum_in or ZERO,
        sum_out=sum_out or ZERO,
        neutral=excluded,
    )


def transfer_within(account_ids: Sequence[uuid.UUID]) -> ColumnElement[bool]:
    """Zählregel (B-U-05): Umbuchung, deren beide Konten in der betrachteten Auswahl liegen."""
    return exists().where(
        Transfer.id == TransactionPart.transfer_id,
        Transfer.out_account_id.in_(account_ids),
        Transfer.in_account_id.in_(account_ids),
    )


def part_conditions(
    f: Filter, visible: Sequence[uuid.UUID], selected: Sequence[uuid.UUID]
) -> list[ColumnElement[bool]]:
    """Filter nach Kategorie und Umbuchung. Nicht sichtbare Umbuchungen verhalten sich wie gewöhnliche Buchungen."""
    out: list[ColumnElement[bool]] = []
    category, transfer = f.category, f.transfer
    if category == "none":
        out += [TransactionPart.category_id.is_(None), ~transfer_within(visible)]
    elif category == "transfer":
        # Ohne Kategorie, aber in der Auswahl gezählt: Das andere Konto ist sichtbar, jedoch nicht ausgewählt
        out += [TransactionPart.category_id.is_(None), transfer_within(visible), ~transfer_within(selected)]
    elif category:
        try:
            wanted = uuid.UUID(category)
        except ValueError:
            raise bad_request("Unbekannte Kategorie.") from None
        children = select(Category.id).where(Category.parent_id == wanted)
        own = TransactionPart.category_id == wanted
        out.append(own if f.exact else or_(own, TransactionPart.category_id.in_(children)))
    if transfer == "no":
        out.append(~transfer_within(visible))
    elif transfer:
        out.append(transfer_within(visible))
    return out


def to_out(db: Session, principal: Principal, txs: Sequence[Transaction]) -> list[TransactionOut]:
    """Ausgabe aus Sicht der Person: Umbuchungen und Regeln nur, soweit sie sie sehen darf (B-U-07, B-C-08)."""
    parts = [p for t in txs for p in t.parts]
    linked: dict[uuid.UUID, Transfer] = {}
    sides: dict[uuid.UUID, dict[uuid.UUID, uuid.UUID]] = {}
    names: dict[uuid.UUID, str] = {}
    if wanted := {p.transfer_id for p in parts if p.transfer_id}:
        names = {a.id: a.name for a, _ in db.execute(visible_accounts(principal)).tuples()}
        linked = {
            t.id: t
            for t in db.scalars(select(Transfer).where(Transfer.id.in_(wanted)))
            if t.out_account_id in names and t.in_account_id in names
        }
        stmt = select(TransactionPart.transfer_id, TransactionPart.id, TransactionPart.transaction_id)
        for transfer_id, part_id, tx_id in db.execute(stmt.where(TransactionPart.transfer_id.in_(linked))).tuples():
            sides.setdefault(cast(uuid.UUID, transfer_id), {})[part_id] = tx_id
    known = {r.id: r.name for r in rules.visible_rules(db, principal)} if any(p.rule_id for p in parts) else {}

    def part_out(p: TransactionPart) -> PartOut:
        transfer = linked.get(p.transfer_id) if p.transfer_id else None
        counter = next((t for i, t in sides[transfer.id].items() if i != p.id), None) if transfer else None
        other = transfers.other_account(transfer, p) if transfer else None
        return PartOut.model_validate(
            {
                "id": p.id,
                "amount": p.amount,
                "category_id": p.category_id,
                "category_source": p.category_source,
                "rule": {"id": p.rule_id, "name": known[p.rule_id]}
                if p.rule_id in known
                else {"id": None, "name": None}
                if p.category_source == "rule"
                else None,
                "note": p.note,
                "transfer": {
                    "id": transfer.id,
                    "account_id": other,
                    "account_name": names[other],
                    "status": "linked" if counter else "expected",
                    "source": transfer.source,
                    "counter_transaction_id": counter,
                    "counter_created": counter is not None and counter == transfer.counter_transaction_id,
                }
                if transfer and other
                else None,
            }
        )

    fields = [f for f in TransactionOut.model_fields if f != "parts"]
    return [
        TransactionOut.model_validate({**{f: getattr(t, f) for f in fields}, "parts": [part_out(p) for p in t.parts]})
        for t in txs
    ]


def one_out(db: Session, principal: Principal, tx: Transaction) -> TransactionOut:
    return to_out(db, principal, [tx])[0]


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


def writable(db: Session, principal: Principal, transaction_id: uuid.UUID, version: int) -> tuple[Transaction, Account]:
    tx, account = get_transaction(db, principal, transaction_id, "edit")
    require_active(account)
    if tx.version != version:
        raise conflict(extra={"current_version": tx.version})
    return tx, account


def record(db: Session, principal: Principal, action: str, tx: Transaction, **details: object) -> None:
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
    tx = add(db, principal, data)
    db.commit()
    return one_out(db, principal, tx)


def add(db: Session, principal: Principal, data: TransactionCreate) -> Transaction:
    """Buchung anlegen; der Aufrufer schreibt fest."""
    account, _ = account_or_404(db, principal, data.account_id, "edit")
    require_active(account)
    categories.assignable(db, data.category_id)
    values = data.model_dump(exclude={"category_id", "transfer"})
    values["tags"] = tags.known_spelling(db, principal, data.tags)
    tx = Transaction(id=uuid7(), **values, source="manual", created_by=principal.user.id)
    set_category(tx.parts[0], data.category_id)
    db.add(tx)
    db.flush()
    if data.transfer:
        transfers.lock(db)
        transfers.connect(db, principal, tx, tx.parts[0], data.transfer.account_id, data.transfer.create)
    else:
        rules.assign_new(db, [tx])
    record(db, principal, "created", tx)
    return tx


def _save(
    db: Session, principal: Principal, tx: Transaction, values: dict[str, object], done: Sequence[str] = ()
) -> TransactionOut:
    changed = [*done, *(k for k, v in values.items() if getattr(tx, k) != v)]
    for k in changed:
        setattr(tx, k, values[k])
    if changed:
        db.flush()
        record(db, principal, "updated", tx, changed=sorted(changed))
        db.commit()
    return one_out(db, principal, tx)


def update_manual(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int, data: TransactionIn
) -> TransactionOut:
    tx, _ = writable(db, principal, transaction_id, version)
    if tx.source != "manual":
        raise bad_request("Angaben der Bank sind unveränderlich. Name und Notiz können Sie ergänzen.")
    moved = (data.amount, data.booking_date) != (tx.amount, tx.booking_date)
    if moved:
        if data.amount != tx.amount and len(tx.parts) > 1:
            raise bad_request(
                "Die Buchung ist aufgeteilt. Bitte heben Sie die Aufteilung auf, bevor Sie den Betrag ändern.",
                {"amount": "Buchung ist aufgeteilt"},
            )
        transfers.lock(db)
        editable = transfers.account_ids(db, principal, "edit")
        for part in tx.parts:
            amount = data.amount if len(tx.parts) == 1 else part.amount
            transfers.follow_change(db, tx, part, amount, data.booking_date, editable)
            part.amount = amount
        tx.amount, tx.booking_date = data.amount, data.booking_date
        transfers.match(db, [tx])
        transfers.touch(tx)
    values = data.model_dump() | {"tags": tags.known_spelling(db, principal, data.tags)}
    return _save(db, principal, tx, values, ["amount", "booking_date"] if moved else ())


def update_own(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int, data: OwnData
) -> TransactionOut:
    tx, _ = writable(db, principal, transaction_id, version)
    own = data.model_dump() | {"tags": tags.known_spelling(db, principal, data.tags)}
    return _save(db, principal, tx, own)


def delete(db: Session, principal: Principal, transaction_id: uuid.UUID, version: int) -> None:
    tx, _ = writable(db, principal, transaction_id, version)
    if tx.source != "manual":
        if tx.source == "bank":
            raise bad_request("Umsätze aus dem Bankabruf lassen sich nicht löschen. Sie stehen so bei der Bank.")
        raise bad_request("Importierte Buchungen lassen sich nur mit dem ganzen Import zurücknehmen.")
    record(db, principal, "deleted", tx)
    receipts = files.receipt_ids(db, Transaction.id == tx.id)
    transfers.before_delete(db, [tx], transfers.account_ids(db, principal, "edit"))
    db.delete(tx)
    db.commit()
    files.remove_receipts(receipts)


# ------------------------------------------------------------------------------------------------- Zuordnung


def set_category(part: TransactionPart, category_id: uuid.UUID | None) -> None:
    """Kategorie von Hand setzen (B-C-06). Ohne Kategorie ist der Teilbetrag wieder offen für Regeln."""
    if part.category_id != category_id or part.category_source == "rule":
        part.category_id, part.rule_id = category_id, None
        part.category_source = "manual" if category_id else None


def _euro(value: Decimal) -> str:
    return f"{value:,.2f} €".replace(",", "#").replace(".", ",").replace("#", ".")


def set_parts(
    db: Session, principal: Principal, transaction_id: uuid.UUID, version: int, wanted: list[PartIn]
) -> TransactionOut:
    """Kategorie, Aufteilung und Umbuchungen einer Buchung festlegen (B-C-01, B-C-04, B-U-08)."""
    transfers.lock(db)
    tx, _ = writable(db, principal, transaction_id, version)
    if difference := tx.amount - sum((p.amount for p in wanted), ZERO):
        raise bad_request(
            f"Die Teilbeträge ergeben nicht den Betrag der Buchung. Differenz: {_euro(difference)}.",
            {"parts": "Summe stimmt nicht"},
            code="sum",
        )
    if tx.pending and any(p.transfer for p in wanted):
        raise bad_request("Der Umsatz ist erst vorgemerkt. Als Umbuchung lässt er sich führen, sobald er gebucht ist.")
    current = {p.id: p for p in tx.parts}
    kept = [p.id for p in wanted if p.id]
    if len(set(kept)) != len(kept) or not set(kept) <= current.keys():
        raise conflict(extra={"current_version": tx.version})
    visible = set(transfers.account_ids(db, principal))
    editable = transfers.account_ids(db, principal, "edit")
    for part in [p for i, p in current.items() if i not in kept]:
        transfers.release(db, tx, part, reject=False, editable=editable)
        tx.parts.remove(part)
    db.flush()
    for position, data in enumerate(wanted, start=1):
        old = current.get(data.id) if data.id else None
        part = old or TransactionPart(id=uuid7(), amount=data.amount, position=position)
        categories.assignable(db, data.category_id, part.category_id)
        # Eine unverändert übernommene Zuordnung durch eine Regel bleibt als solche erkennbar
        if data.category_id != part.category_id:
            set_category(part, data.category_id)
        if old and data.amount != old.amount:
            transfers.release(db, tx, old, reject=False, editable=editable)
        part.position, part.amount, part.note = position, data.amount, data.note
        if old is None:
            tx.parts.append(part)
        db.flush()
        _set_transfer(db, principal, tx, part, data, visible)
    transfers.touch(tx)
    db.flush()
    transfers.match(db, [tx])
    record(db, principal, "assigned", tx, parts=len(wanted))
    db.commit()
    db.refresh(tx, ["parts"])
    return one_out(db, principal, tx)


def _set_transfer(
    db: Session, principal: Principal, tx: Transaction, part: TransactionPart, data: PartIn, visible: set[uuid.UUID]
) -> None:
    transfer = db.get_one(Transfer, part.transfer_id) if part.transfer_id else None
    seen = transfer is not None and {transfer.out_account_id, transfer.in_account_id} <= visible
    target = data.transfer.account_id if data.transfer else None
    editable = transfers.account_ids(db, principal, "edit")
    if transfer and target is None:
        # Von einer nicht sichtbaren Umbuchung weiß die Person nichts; sie bleibt unverändert bestehen
        if seen:
            transfers.release(db, tx, part, reject=True, editable=editable)
        return
    if target is None or (transfer and seen and transfers.other_account(transfer, part) == target):
        return
    if transfer:
        transfers.release(db, tx, part, reject=seen, editable=editable)
    transfers.connect(db, principal, tx, part, target, bool(data.transfer and data.transfer.create))


def categorize(db: Session, principal: Principal, ids: list[uuid.UUID], category_id: uuid.UUID | None) -> CategorizeOut:
    """Eine Kategorie für mehrere markierte Buchungen (B-UI-04)."""
    categories.assignable(db, category_id)
    txs = [get_transaction(db, principal, i, "edit") for i in dict.fromkeys(ids)]
    changed = skipped = 0
    for tx, account in txs:
        require_active(account)
        if len(tx.parts) != 1:
            skipped += 1
            continue
        set_category(tx.parts[0], category_id)
        transfers.touch(tx)
        changed += 1
        record(db, principal, "assigned", tx, parts=1)
    db.commit()
    return CategorizeOut(changed=changed, skipped=skipped)
