"""Umbuchungen zwischen eigenen Konten (B-U-01 bis B-U-09).

Verknüpft werden Teilbeträge, nicht Buchungen. Salden ändern sich dadurch nie: Beide Buchungen bleiben bestehen.

Die automatische Erkennung arbeitet über alle Konten des Haushalts. Was eine Person davon sieht, entscheidet erst die
Ausgabe: Eine Umbuchung ist nur sichtbar, wenn beide Konten sichtbar sind. Sonst erscheint die Buchung wie jede andere,
und keine Meldung, Zahl oder Ablehnung verrät das andere Konto (B-U-07, B-R-06).
"""

import uuid
from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import case, delete, exists, func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.authz.accounts import RANK, account_or_404, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.core.ids import uuid7
from app.core.time import utcnow
from app.models import Account, Rule, Transaction, TransactionPart, Transfer, TransferRejection
from app.services import audit
from app.services.settings import get_system_settings

_LOCK = 1_112_426_059  # beliebige, feste Kennung der Sperre
#: Wählt eine Person das Gegenkonto selbst, darf die Gegenbuchung weiter entfernt liegen
MANUAL_DAYS = 14
MAX_PROPOSALS = 100
_HINTS = ("umbuchung", "uebertrag", "übertrag", "ausgleich", "kreditkarte", "taschengeld", "sparen", "einzahlung")


def lock(db: Session) -> None:
    """Verknüpfungen entstehen nacheinander, sonst könnten zwei Importe einander gegenseitig erwarten."""
    db.execute(select(func.pg_advisory_xact_lock(_LOCK)))


def accounts(db: Session, principal: Principal) -> list[Account]:
    return [a for a, _ in db.execute(visible_accounts(principal)).tuples()]


def account_ids(db: Session, principal: Principal, minimum: str = "view", active: bool = False) -> list[uuid.UUID]:
    rows = db.execute(visible_accounts(principal)).tuples()
    return [a.id for a, level in rows if RANK[level] >= RANK[minimum] and not (active and a.archived_at)]


def other_account(transfer: Transfer, part: TransactionPart) -> uuid.UUID:
    return transfer.in_account_id if part.amount < 0 else transfer.out_account_id


def touch(tx: Transaction) -> None:
    """Neue Version: Eine offene, ältere Ansicht darf die Zuordnung nicht unbemerkt überschreiben."""
    tx.updated_at = utcnow()


def _sides(db: Session, transfer_id: uuid.UUID) -> list[tuple[TransactionPart, Transaction]]:
    stmt = select(TransactionPart, Transaction).join(Transaction, Transaction.id == TransactionPart.transaction_id)
    return list(db.execute(stmt.where(TransactionPart.transfer_id == transfer_id)).tuples())


# ------------------------------------------------------------------------------------------------- Suchen


@dataclass
class _Household:
    """Stand des Haushalts für einen Durchlauf der Erkennung."""

    days: int
    active: dict[uuid.UUID, Account] = field(default_factory=dict)
    ibans: dict[str, uuid.UUID] = field(default_factory=dict)
    rejected: set[tuple[uuid.UUID, uuid.UUID]] = field(default_factory=set)

    def is_rejected(self, tx: Transaction, other: uuid.UUID) -> bool:
        """``other``: Buchung oder, bei fehlender Gegenbuchung, Konto."""
        return (tx.id, other) in self.rejected or (other, tx.id) in self.rejected

    def named_account(self, tx: Transaction) -> uuid.UUID | None:
        """Eigenes Konto, das die Buchung über die IBAN der Gegenseite nennt."""
        target = self.ibans.get(tx.counterparty_iban or "")
        return target if target != tx.account_id else None


def _household(db: Session, accounts: Iterable[uuid.UUID]) -> _Household:
    h = _Household(get_system_settings(db).transfer_days)
    for a in db.scalars(select(Account).where(Account.archived_at.is_(None))):
        h.active[a.id] = a
        if a.iban:
            h.ibans[a.iban] = a.id
    ids = select(Transaction.id).where(Transaction.account_id.in_(list(accounts)))
    r = TransferRejection
    stmt = select(r.transaction_id, func.coalesce(r.other_transaction_id, r.account_id))
    h.rejected = set(
        db.execute(stmt.where(or_(r.transaction_id.in_(ids), r.other_transaction_id.in_(ids)))).tuples().all()
    )
    return h


def _alone() -> object:
    """Bedingung: Der Teilbetrag ist die einzige Seite seiner Umbuchung."""
    twin = aliased(TransactionPart)
    return ~exists().where(twin.transfer_id == TransactionPart.transfer_id, twin.id != TransactionPart.id)


def _missing_account() -> object:
    return case((TransactionPart.amount < 0, Transfer.in_account_id), else_=Transfer.out_account_id)


Found = tuple[TransactionPart, Transaction]


def _expected(db: Session, accounts: Iterable[uuid.UUID]) -> dict[tuple[uuid.UUID, Decimal], list[Found]]:
    """Offene Umbuchungen, deren Gegenbuchung auf diesen Konten erwartet wird, nach Konto und gesuchtem Betrag."""
    stmt = (
        select(TransactionPart, Transaction, _missing_account())  # type: ignore[call-overload]
        .join(Transaction, Transaction.id == TransactionPart.transaction_id)
        .join(Transfer, Transfer.id == TransactionPart.transfer_id)
        .where(_missing_account().in_(list(accounts)), _alone())  # type: ignore[attr-defined]
    )
    out: dict[tuple[uuid.UUID, Decimal], list[Found]] = defaultdict(list)
    for part, tx, account_id in db.execute(stmt):
        out[(account_id, -part.amount)].append((part, tx))
    return out


def _free(db: Session, h: _Household, tx: Transaction, part: TransactionPart, account_id: uuid.UUID, days: int,
          strict: bool = True) -> list[Found]:  # fmt: skip
    """Noch nicht verknüpfte Gegenbuchungen auf einem Konto, die zeitlich nächste zuerst."""
    window = timedelta(days=days)
    rows = db.execute(
        select(TransactionPart, Transaction)
        .join(Transaction, Transaction.id == TransactionPart.transaction_id)
        .where(
            Transaction.account_id == account_id,
            TransactionPart.amount == -part.amount,
            TransactionPart.transfer_id.is_(None),
            Transaction.pending.is_(False),
            Transaction.booking_date.between(tx.booking_date - window, tx.booking_date + window),
        )
        .limit(50)
    ).tuples()
    found = [
        (p, t)
        for p, t in rows
        # Nennt die andere Buchung selbst ein eigenes Konto, muss es dieses sein
        if h.named_account(t) in (None, tx.account_id) and not (strict and h.is_rejected(tx, t.id))
    ]
    return sorted(found, key=lambda f: (_distance(tx, f[1]), f[1].id))


def _distance(a: Transaction, b: Transaction) -> int:
    return abs((a.booking_date - b.booking_date).days)


def _only(h: _Household, tx: Transaction, found: list[Found]) -> Found | None:
    """Der eindeutige Treffer (B-U-02): der einzige oder der einzige, der seinerseits dieses Konto nennt."""
    if len(found) == 1:
        return found[0]
    named = [f for f in found if h.named_account(f[1]) == tx.account_id]
    return named[0] if len(named) == 1 else None


# ------------------------------------------------------------------------------------------------- Verknüpfen


def join(db: Session, tx: Transaction, part: TransactionPart, found: Found, source: str) -> None:
    other_part, other_tx = found
    if other_part.transfer_id is None:
        expect(db, other_tx, other_part, tx.account_id, source)
    part.transfer_id = other_part.transfer_id
    touch(tx)
    touch(other_tx)
    db.flush()


def expect(db: Session, tx: Transaction, part: TransactionPart, account_id: uuid.UUID, source: str) -> Transfer:
    """Umbuchung mit erst einer Seite: „Gegenbuchung erwartet“ (B-U-03)."""
    out, into = (tx.account_id, account_id) if part.amount < 0 else (account_id, tx.account_id)
    transfer = Transfer(id=uuid7(), out_account_id=out, in_account_id=into, source=source)
    db.add(transfer)
    db.flush()
    part.transfer_id = transfer.id
    touch(tx)
    db.flush()
    return transfer


def create_counter(db: Session, tx: Transaction, part: TransactionPart, transfer: Transfer,
                   user_id: uuid.UUID | None) -> Transaction:  # fmt: skip
    """Gegenbuchung selbst anlegen (B-U-04). Ihr Text nennt das andere Konto nicht (B-U-07)."""
    counter = Transaction(
        id=uuid7(),
        account_id=other_account(transfer, part),
        source="manual",
        booking_date=tx.booking_date,
        amount=-part.amount,
        purpose="Einzahlung" if part.amount < 0 else "Auszahlung",
        created_by=user_id,
    )
    counter.parts[0].transfer_id = transfer.id
    db.add(counter)
    db.flush()
    transfer.counter_transaction_id = counter.id
    db.flush()
    return counter


def match(db: Session, txs: Sequence[Transaction], rules: dict[uuid.UUID, Rule] | None = None) -> None:
    """Neue oder geänderte Buchungen mit Gegenbuchungen verbinden.

    1. eine erwartete Gegenbuchung ist eingetroffen, 2. die IBAN der Gegenseite ist ein eigenes Konto, 3. eine Regel
    nennt das Gegenkonto (``rules``: Buchung → Regel). Mehrdeutiges bleibt offen und erscheint als Vorschlag.
    """
    if not txs:
        return
    lock(db)
    db.flush()
    accounts = {t.account_id for t in txs}
    h = _household(db, accounts)
    expected = _expected(db, accounts)
    for tx in sorted(txs, key=lambda t: (t.booking_date, t.id)):
        if tx.account_id not in h.active:
            continue
        rule = (rules or {}).get(tx.id)
        for part in tx.parts:
            if part.transfer_id is not None:
                _complete(db, h, tx, part, rule)
                continue
            hits = [
                f
                for f in expected.get((tx.account_id, part.amount), [])
                if f[1].account_id != tx.account_id
                and _distance(tx, f[1]) <= h.days
                and h.named_account(tx) in (None, f[1].account_id)
                and not h.is_rejected(tx, f[1].id)
            ]
            if hits:
                hit = min(hits, key=lambda f: (_distance(tx, f[1]), f[1].id))
                expected[(tx.account_id, part.amount)].remove(hit)
                join(db, tx, part, hit, "auto")
            elif len(tx.parts) == 1:
                _by_account(db, h, tx, part, rule)


def _by_account(db: Session, h: _Household, tx: Transaction, part: TransactionPart, rule: Rule | None) -> None:
    named = h.named_account(tx)
    target = named or (rule.transfer_account_id if rule else None)
    if target is None or target == tx.account_id or target not in h.active or h.is_rejected(tx, target):
        return
    found = _free(db, h, tx, part, target, h.days)
    source = "auto" if named else "rule"
    if hit := _only(h, tx, found):
        join(db, tx, part, hit, source)
    elif not found:
        transfer = expect(db, tx, part, target, source)
        if rule and rule.transfer_create and rule.transfer_account_id == target:
            create_counter(db, tx, part, transfer, rule.created_by)


def _complete(db: Session, h: _Household, tx: Transaction, part: TransactionPart, rule: Rule | None) -> None:
    """Bereits als Umbuchung markiert: fehlende Gegenbuchung suchen oder laut Regel anlegen."""
    transfer = db.get_one(Transfer, part.transfer_id)
    if len(_sides(db, transfer.id)) > 1:
        return
    target = other_account(transfer, part)
    if target not in h.active:
        return
    found = _free(db, h, tx, part, target, h.days)
    if hit := _only(h, tx, found):
        hit[0].transfer_id = transfer.id
        touch(tx)
        touch(hit[1])
        db.flush()
    elif not found and rule and rule.transfer_create and rule.transfer_account_id == target:
        create_counter(db, tx, part, transfer, rule.created_by)


def connect(db: Session, principal: Principal, tx: Transaction, part: TransactionPart, account_id: uuid.UUID,
            create: bool) -> None:  # fmt: skip
    """Teilbetrag auf Wunsch einer Person als Umbuchung mit einem Konto führen."""
    account, _ = account_or_404(db, principal, account_id, "edit")
    if account.id == tx.account_id:
        raise bad_request("Eine Umbuchung braucht zwei verschiedene Konten.")
    if account.archived_at is not None:
        raise bad_request(f"Das Konto „{account.name}“ ist archiviert.")
    h = _household(db, [tx.account_id])
    days = max(h.days, MANUAL_DAYS)
    waiting = [
        f
        for f in _expected(db, [tx.account_id]).get((tx.account_id, part.amount), [])
        if f[1].account_id == account.id and _distance(tx, f[1]) <= days
    ]
    found = sorted(waiting, key=lambda f: _distance(tx, f[1])) + _free(db, h, tx, part, account.id, days, strict=False)
    if found:
        join(db, tx, part, found[0], "manual")
        return
    transfer = expect(db, tx, part, account.id, "manual")
    if create:
        create_counter(db, tx, part, transfer, principal.user.id)


# ------------------------------------------------------------------------------------------------- Lösen


def forget_unseen(db: Session, tx: Transaction, part: TransactionPart, principal: Principal) -> None:
    """Eine Umbuchung mit einem nicht sichtbaren Konto gilt für die Person als nicht vorhanden (B-U-07)."""
    if part.transfer_id is None:
        return
    transfer = db.get_one(Transfer, part.transfer_id)
    if not {transfer.out_account_id, transfer.in_account_id} <= set(account_ids(db, principal)):
        release(db, tx, part, reject=False, editable=account_ids(db, principal, "edit"))


def release(
    db: Session, tx: Transaction, part: TransactionPart, *, reject: bool, editable: Collection[uuid.UUID]
) -> None:
    """Teilbetrag aus seiner Umbuchung lösen.

    ``reject``: Eine Person hebt die Umbuchung bewusst auf. Beide Seiten werden frei, und das Paar wird gemerkt. Sonst
    fällt nur diese Seite weg, und auf der anderen wird die Gegenbuchung wieder erwartet. Eine von der Anwendung
    angelegte Gegenbuchung verschwindet in beiden Fällen, solange kein Kontoauszug sie bestätigt hat und die Person
    ihr Konto bearbeiten darf (``editable``).
    """
    if part.transfer_id is None:
        return
    transfer = db.get_one(Transfer, part.transfer_id)
    others = [(p, t) for p, t in _sides(db, transfer.id) if p.id != part.id]
    part.transfer_id = None
    touch(tx)
    if reject and not others:
        db.add(TransferRejection(transaction_id=tx.id, account_id=other_account(transfer, part)))
    keep = False
    for other_part, other_tx in others:
        created = other_tx.id == transfer.counter_transaction_id and other_tx.source == "manual"
        if created and len(other_tx.parts) == 1 and other_tx.account_id in editable:
            other_part.transfer_id = None
            transfer.counter_transaction_id = None
            db.flush()
            db.delete(other_tx)
        elif reject:
            other_part.transfer_id = None
            touch(other_tx)
            db.add(TransferRejection(transaction_id=tx.id, other_transaction_id=other_tx.id))
        else:
            touch(other_tx)
            keep = True
    db.flush()
    if not keep:
        db.delete(transfer)
        db.flush()


def before_delete(db: Session, txs: Sequence[Transaction], editable: Collection[uuid.UUID]) -> None:
    """Vor dem Löschen von Buchungen aufrufen: löst ihre Umbuchungen."""
    ids = [t.id for t in txs]
    stmt = (
        select(Transaction)
        .join(TransactionPart, TransactionPart.transaction_id == Transaction.id)
        .where(TransactionPart.transfer_id.is_not(None))
        .options(selectinload(Transaction.parts))
    )
    lock(db)
    for start in range(0, len(ids), 5000):
        for tx in db.scalars(stmt.where(Transaction.id.in_(ids[start : start + 5000])).distinct()).all():
            for part in tx.parts:
                release(db, tx, part, reject=False, editable=editable)


def follow_change(
    db: Session, tx: Transaction, part: TransactionPart, amount: Decimal, day: date, editable: Collection[uuid.UUID]
) -> None:
    """Betrag oder Tag einer von Hand erfassten Buchung ändert sich; der Teilbetrag trägt noch die alten Werte."""
    if part.transfer_id is None:
        return
    transfer = db.get_one(Transfer, part.transfer_id)
    others = [(p, t) for p, t in _sides(db, transfer.id) if p.id != part.id]
    same_direction = (amount < 0) == (part.amount < 0)
    if same_direction and not others:
        return  # die Gegenbuchung wird nun mit dem neuen Betrag erwartet
    if same_direction and others[0][1].id == transfer.counter_transaction_id and others[0][1].source == "manual":
        counter_part, counter = others[0]
        if len(counter.parts) == 1 and counter.account_id in editable:
            counter.amount = counter_part.amount = -amount
            counter.booking_date = day
            return
    if amount != part.amount:
        release(db, tx, part, reject=False, editable=editable)


# ------------------------------------------------------------------------------------------------- Für Personen


def _audit(db: Session, principal: Principal, action: str, tx: Transaction, **details: object) -> None:
    audit.record(
        db,
        f"transfer.{action}",
        principal.actor,
        object_type="transaction",
        object_id=tx.id,
        details={"account_id": str(tx.account_id), **details},
    )


def get_transfer(db: Session, principal: Principal, transfer_id: uuid.UUID) -> tuple[Transfer, list[Found]]:
    """Umbuchung, deren beide Konten sichtbar sind und von denen die Person mindestens eines bearbeiten darf."""
    lock(db)
    transfer = db.get(Transfer, transfer_id)
    levels = {a.id: level for a, level in db.execute(visible_accounts(principal)).tuples()}
    if transfer is None or not {transfer.out_account_id, transfer.in_account_id} <= levels.keys():
        raise not_found()
    if all(RANK[levels[i]] < RANK["edit"] for i in (transfer.out_account_id, transfer.in_account_id)):
        account_or_404(db, principal, transfer.out_account_id, "edit")
    return transfer, _sides(db, transfer.id)


def dissolve(db: Session, principal: Principal, transfer_id: uuid.UUID) -> None:
    transfer, sides = get_transfer(db, principal, transfer_id)
    # Von der ursprünglichen Buchung aus lösen, damit eine angelegte Gegenbuchung mit verschwindet
    part, tx = min(sides, key=lambda s: s[1].id == transfer.counter_transaction_id)
    _audit(db, principal, "dissolved", tx)
    release(db, tx, part, reject=True, editable=account_ids(db, principal, "edit"))
    db.commit()


def add_counter(db: Session, principal: Principal, transfer_id: uuid.UUID) -> None:
    transfer, sides = get_transfer(db, principal, transfer_id)
    if len(sides) != 1:
        raise bad_request("Die Gegenbuchung ist bereits vorhanden.")
    part, tx = sides[0]
    account, _ = account_or_404(db, principal, other_account(transfer, part), "edit")
    if account.archived_at is not None:
        raise bad_request(f"Das Konto „{account.name}“ ist archiviert.")
    counter = create_counter(db, tx, part, transfer, principal.user.id)
    touch(tx)
    _audit(db, principal, "counter_created", tx, counter_transaction_id=str(counter.id))
    db.commit()


def editable_part(db: Session, principal: Principal, part_id: uuid.UUID) -> Found:
    part = db.get(TransactionPart, part_id)
    if part is None:
        raise not_found()
    tx = db.get_one(Transaction, part.transaction_id)
    account_or_404(db, principal, tx.account_id, "edit")
    return part, tx


def link(db: Session, principal: Principal, part_id: uuid.UUID, other_part_id: uuid.UUID) -> None:
    """Vorschlag annehmen."""
    lock(db)
    part, tx = editable_part(db, principal, part_id)
    other_part, other_tx = editable_part(db, principal, other_part_id)
    forget_unseen(db, tx, part, principal)
    forget_unseen(db, other_tx, other_part, principal)
    if part.transfer_id or other_part.transfer_id:
        raise bad_request("Der Vorschlag ist nicht mehr aktuell. Bitte laden Sie die Seite neu.", code="stale")
    if tx.account_id == other_tx.account_id or part.amount != -other_part.amount:
        raise bad_request("Eine Umbuchung braucht zwei Konten und entgegengesetzt gleiche Beträge.")
    join(db, tx, part, (other_part, other_tx), "manual")
    _audit(db, principal, "linked", tx, other_transaction_id=str(other_tx.id))
    db.commit()


def reject(db: Session, principal: Principal, part_id: uuid.UUID, other_part_id: uuid.UUID) -> None:
    """Vorschlag ablehnen; dieses Paar wird nicht erneut vorgeschlagen (B-U-02)."""
    _, tx = editable_part(db, principal, part_id)
    _, other_tx = editable_part(db, principal, other_part_id)
    db.add(TransferRejection(transaction_id=tx.id, other_transaction_id=other_tx.id))
    _audit(db, principal, "rejected", tx, other_transaction_id=str(other_tx.id))
    db.commit()


@dataclass
class Proposal:
    out: Found
    into: Found
    reason: str
    rank: int


def _words(tx: Transaction) -> str:
    return " ".join(filter(None, (tx.counterparty_name, tx.purpose, tx.booking_text))).casefold()


def proposals(db: Session, principal: Principal) -> list[Proposal]:
    """Mögliche Umbuchungen zwischen Konten, die die Person bearbeiten darf, die wahrscheinlichsten zuerst."""
    ids = account_ids(db, principal, "edit", active=True)
    if len(ids) < 2:
        return []
    h = _household(db, ids)
    accounts = {a: h.active[a] for a in ids}
    p1, p2 = aliased(TransactionPart), aliased(TransactionPart)
    t1, t2 = aliased(Transaction), aliased(Transaction)
    rows = db.execute(
        select(p1, t1, p2, t2)
        .join(t1, t1.id == p1.transaction_id)
        .join(p2, p2.amount == -p1.amount)
        .join(t2, t2.id == p2.transaction_id)
        .where(
            p1.amount < 0,
            p1.transfer_id.is_(None),
            p2.transfer_id.is_(None),
            t1.pending.is_(False),
            t2.pending.is_(False),
            t1.account_id.in_(ids),
            t2.account_id.in_(ids),
            t1.account_id != t2.account_id,
            t2.booking_date.between(t1.booking_date - h.days, t1.booking_date + h.days),
        )
        .order_by(t1.booking_date.desc(), t1.id, t2.id)
        .limit(1000)
    ).tuples()
    out = []
    for a, ta, b, tb in rows:
        named = (h.named_account(ta), h.named_account(tb))
        if h.is_rejected(ta, tb.id) or named[0] not in (None, tb.account_id) or named[1] not in (None, ta.account_id):
            continue
        words = f"{_words(ta)} {_words(tb)}"
        labels = [x.casefold() for i in (ta.account_id, tb.account_id) for x in (accounts[i].name, accounts[i].holder)
                  if x and len(x) > 3]  # fmt: skip
        if any(named):
            rank, reason = 0, "IBAN eines eigenen Kontos, gleicher Betrag, mehrere Buchungen möglich"
        elif any(w in words for w in (*_HINTS, *labels)):
            rank, reason = 1, "Gleicher Betrag, zeitlich nah, Text deutet auf eine Umbuchung"
        else:
            rank, reason = 2, "Nur Betrag und Zeitraum passen"
        out.append(Proposal((a, ta), (b, tb), reason, rank * 100 + _distance(ta, tb)))
    return sorted(out, key=lambda p: p.rank)[:MAX_PROPOSALS]


def waiting(db: Session, principal: Principal) -> list[Found]:
    """Umbuchungen mit fehlender Gegenbuchung, soweit beide Konten sichtbar sind."""
    ids = account_ids(db, principal)
    stmt = (
        select(TransactionPart, Transaction)
        .join(Transaction, Transaction.id == TransactionPart.transaction_id)
        .join(Transfer, Transfer.id == TransactionPart.transfer_id)
        .where(Transfer.out_account_id.in_(ids), Transfer.in_account_id.in_(ids), _alone())  # type: ignore[arg-type]
        .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
        .limit(500)
    )
    return list(db.execute(stmt).tuples())


def cleanup(db: Session) -> None:
    """Umbuchungen ohne jede Seite entfernen, etwa nach dem Löschen eines Kontos."""
    orphan = ~exists().where(TransactionPart.transfer_id == Transfer.id)
    db.execute(delete(Transfer).where(orphan).execution_options(synchronize_session=False))
