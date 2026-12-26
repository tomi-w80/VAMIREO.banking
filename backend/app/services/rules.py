"""Regeln zur automatischen Zuordnung (B-C-05 bis B-C-08).

Die Regeln haben eine feste Reihenfolge; für jede Buchung entscheidet allein die erste passende. Eine Regel wirkt nur
auf Konten, die ihr Ersteller zum Zeitpunkt der Anwendung bearbeiten darf. Von Hand gesetzte Kategorien, vorhandene
eigene Namen und aufgeteilte Buchungen ändert sie nie.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.authz.accounts import account_or_404, sees_all
from app.authz.principal import Principal, load_principal
from app.core.errors import bad_request, conflict, not_found
from app.models import Rule, Transaction, TransactionPart, User
from app.schemas.assignment import RuleApplied, RuleIn, RuleOut, RulePreview
from app.services import audit, categories, transfers

SAMPLES = 20


def _norm(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def _alternatives(value: str | None) -> tuple[str, ...]:
    """„FRISCHO; Kauflust“: Eine der durch Semikolon getrennten Angaben muss enthalten sein."""
    return tuple(a for a in (_norm(part) for part in (value or "").split(";")) if a)


@dataclass
class _Compiled:
    rule: Rule
    accounts: frozenset[uuid.UUID]
    counterparty: tuple[str, ...]
    text: tuple[str, ...]


@dataclass
class _Haystack:
    tx: Transaction
    counterparty: str
    text: str


def _hits(c: _Compiled, h: _Haystack) -> bool:
    r, tx = c.rule, h.tx
    size = abs(tx.amount)
    return (
        tx.account_id in c.accounts
        and (r.direction is None or (tx.amount > 0) == (r.direction == "in"))
        and (r.amount_min is None or size >= r.amount_min)
        and (r.amount_max is None or size <= r.amount_max)
        and (r.iban is None or tx.counterparty_iban == r.iban)
        and (r.creditor_id is None or tx.creditor_id == r.creditor_id)
        and (not c.counterparty or any(a in h.counterparty for a in c.counterparty))
        and (not c.text or any(a in h.text for a in c.text))
    )


class Matcher:
    """Aktive Regeln in ihrer Reihenfolge mit den Konten, auf die sie wirken dürfen."""

    def __init__(self, db: Session, rules: Sequence[Rule] | None = None) -> None:
        if rules is None:
            rules = list(db.scalars(select(Rule).where(Rule.is_active).order_by(Rule.position, Rule.id)))
        scopes: dict[uuid.UUID | None, frozenset[uuid.UUID]] = {None: frozenset()}
        self.rules: list[_Compiled] = []
        for r in rules:
            if r.created_by not in scopes:
                scopes[r.created_by] = _scope(db, r.created_by)
            scope = scopes[r.created_by]
            if r.account_id:
                scope = scope & {r.account_id}
            if r.transfer_account_id and r.transfer_account_id not in scopes[r.created_by]:
                continue  # Der Ersteller darf das Gegenkonto nicht mehr bearbeiten
            if scope:
                self.rules.append(_Compiled(r, scope, _alternatives(r.counterparty), _alternatives(r.text)))

    def first(self, tx: Transaction) -> Rule | None:
        if not self.rules:
            return None
        hay = _Haystack(tx, _norm(tx.counterparty_name), _norm(f"{tx.purpose or ''} {tx.booking_text or ''}"))
        return next((c.rule for c in self.rules if _hits(c, hay)), None)


def _scope(db: Session, user_id: uuid.UUID | None) -> frozenset[uuid.UUID]:
    """Aktive Konten, die diese Person bearbeiten darf. Gesperrte Personen haben keine Rechte."""
    user = db.get(User, user_id) if user_id else None
    return frozenset(transfers.account_ids(db, load_principal(db, user), "edit", active=True)) if user else frozenset()


def _assign(rule: Rule, tx: Transaction) -> bool:
    """Kategorie und Name setzen; gibt zurück, ob sich etwas geändert hat."""
    if len(tx.parts) != 1:
        return False
    part, changed = tx.parts[0], False
    if rule.category_id and part.category_source != "manual":
        changed = part.category_id != rule.category_id
        if changed or part.rule_id != rule.id:
            part.category_id, part.category_source, part.rule_id = rule.category_id, "rule", rule.id
    if rule.display_name and not tx.display_name:
        tx.display_name = rule.display_name
        changed = True
    if changed:
        transfers.touch(tx)
    return changed


def assign_new(db: Session, txs: Sequence[Transaction]) -> None:
    """Neue Buchungen zuordnen: Kategorie, Name und Umbuchung. Vorgemerkte werden noch keine Umbuchung (B-F-12)."""
    matcher = Matcher(db)
    chosen: dict[uuid.UUID, Rule] = {}
    for tx in txs:
        if rule := matcher.first(tx):
            _assign(rule, tx)
            if rule.transfer_account_id:
                chosen[tx.id] = rule
    db.flush()
    transfers.match(db, [t for t in txs if not t.pending], chosen)


# ------------------------------------------------------------------------------------------------- Pflege


def _manages(principal: Principal, rule: Rule) -> bool:
    return rule.created_by == principal.user.id or sees_all(principal.permissions)


def visible_rules(db: Session, principal: Principal) -> list[Rule]:
    """Eigene Regeln, für Personen mit allen Konten sämtliche.

    Andere sehen eine fremde Regel nur, wenn sie eines ihrer Konten nennt oder dort etwas zugeordnet hat, und nie, wenn
    sie dabei von einem nicht freigegebenen Konto erführen (B-C-08, B-R-06).
    """
    rules = list(db.scalars(select(Rule).order_by(Rule.position, Rule.id)))
    if all(_manages(principal, r) for r in rules):
        return rules
    ids = set(transfers.account_ids(db, principal))
    used = set(
        db.scalars(
            select(TransactionPart.rule_id)
            .join(Transaction, Transaction.id == TransactionPart.transaction_id)
            .where(Transaction.account_id.in_(ids), TransactionPart.rule_id.is_not(None))
            .distinct()
        )
    )
    return [
        r
        for r in rules
        if _manages(principal, r)
        or (
            {a for a in (r.account_id, r.transfer_account_id) if a} <= ids
            and (r.account_id is not None or r.id in used)
        )
    ]


def list_rules(db: Session, principal: Principal) -> list[RuleOut]:
    owners = dict(db.execute(select(User.id, User)).tuples().all())
    out = []
    for r in visible_rules(db, principal):
        owner = owners.get(r.created_by) if r.created_by else None
        out.append(
            RuleOut.model_validate(
                {
                    **{f: getattr(r, f) for f in (*RuleIn.model_fields, "id", "version")},
                    "owner": owner.display_name if owner else None,
                    "own": r.created_by == principal.user.id,
                    "editable": _manages(principal, r),
                }
            )
        )
    return out


def _get(db: Session, principal: Principal, rule_id: uuid.UUID, version: int) -> Rule:
    rule = next((r for r in visible_rules(db, principal) if r.id == rule_id), None)
    if rule is None:
        raise not_found()
    if not _manages(principal, rule):
        raise bad_request("Diese Regel gehört einer anderen Person.")
    if rule.version != version:
        raise conflict(extra={"current_version": rule.version})
    return rule


def _check(db: Session, principal: Principal, data: RuleIn, rule: Rule | None) -> None:
    """Genannte Konten müssen die bearbeitende Person und der Ersteller bearbeiten dürfen."""
    for name in ("account_id", "transfer_account_id"):
        account_id = getattr(data, name)
        if account_id is None:
            continue
        account_or_404(db, principal, account_id, "edit")
        if rule and rule.created_by != principal.user.id and account_id not in _scope(db, rule.created_by):
            raise bad_request(
                "Die Person, der die Regel gehört, darf dieses Konto nicht bearbeiten.", {name: "Nicht möglich"}
            )
    categories.assignable(db, data.category_id, rule.category_id if rule else None)


def _audit(db: Session, principal: Principal, action: str, rule: Rule, **details: object) -> None:
    audit.record(db, f"rule.{action}", principal.actor, object_type="rule", object_id=rule.id, details=details or None)


def create(db: Session, principal: Principal, data: RuleIn) -> uuid.UUID:
    _check(db, principal, data, None)
    last = db.scalar(select(func.max(Rule.position))) or 0
    rule = Rule(**data.model_dump(), position=last + 1, created_by=principal.user.id)
    db.add(rule)
    db.flush()
    _audit(db, principal, "created", rule)
    db.commit()
    return rule.id


def update(db: Session, principal: Principal, rule_id: uuid.UUID, version: int, data: RuleIn) -> None:
    rule = _get(db, principal, rule_id, version)
    _check(db, principal, data, rule)
    for k, v in data.model_dump().items():
        setattr(rule, k, v)
    db.flush()
    _audit(db, principal, "updated", rule)
    db.commit()


def move(db: Session, principal: Principal, rule_id: uuid.UUID, version: int, up: bool) -> None:
    """Platz mit der nächsten Regel tauschen, die die Person ebenfalls pflegt."""
    rule = _get(db, principal, rule_id, version)
    mine = [r for r in visible_rules(db, principal) if _manages(principal, r)]
    i = mine.index(rule) + (-1 if up else 1)
    if not 0 <= i < len(mine):
        return
    other = mine[i]
    rule.position, other.position = other.position, rule.position
    db.flush()
    _audit(db, principal, "moved", rule)
    db.commit()


def delete(db: Session, principal: Principal, rule_id: uuid.UUID, version: int) -> None:
    """Vorhandene Zuordnungen bleiben bestehen."""
    rule = _get(db, principal, rule_id, version)
    _audit(db, principal, "deleted", rule)
    db.delete(rule)
    db.commit()


# ------------------------------------------------------------------------------------------------- Test und Anwendung


def _candidates(db: Session, matcher: Matcher, rule: Rule) -> Iterable[tuple[Transaction, Rule]]:
    """Vorhandene Buchungen, auf die die Bedingungen der Regel zutreffen, mit der tatsächlich entscheidenden Regel."""
    own = next((c for c in matcher.rules if c.rule is rule), None)
    if own is None:
        return
    single = Matcher.__new__(Matcher)
    single.rules = [own]
    stmt = (
        select(Transaction)
        .where(Transaction.account_id.in_(own.accounts))
        .options(selectinload(Transaction.parts))
        .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
    )
    for tx in db.scalars(stmt):
        if single.first(tx):
            yield tx, matcher.first(tx) or rule


def _effect(rule: Rule, tx: Transaction) -> bool:
    """Würde die Regel diese Buchung ändern?"""
    if len(tx.parts) != 1:
        return False
    part = tx.parts[0]
    return bool(
        (rule.category_id and part.category_source != "manual" and part.category_id != rule.category_id)
        or (rule.display_name and not tx.display_name)
        or (rule.transfer_account_id not in (None, tx.account_id) and part.transfer_id is None)
    )


def preview(db: Session, principal: Principal, data: RuleIn, rule_id: uuid.UUID | None) -> RulePreview:
    """Wirkung auf vorhandene Buchungen vor dem Speichern (B-C-05). Es wird nichts geändert."""
    from app.services.transactions import to_out

    old = next((r for r in visible_rules(db, principal) if r.id == rule_id), None) if rule_id else None
    if rule_id and (old is None or not _manages(principal, old)):
        raise not_found()
    _check(db, principal, data, old)
    values = data.model_dump()
    values["is_active"] = True
    draft = Rule(**values, created_by=old.created_by if old else principal.user.id, position=0)
    rules = list(db.scalars(select(Rule).where(Rule.is_active).order_by(Rule.position, Rule.id)))
    if old in rules:
        rules[rules.index(old)] = draft
    else:
        rules.append(draft)
    matching = changing = earlier = manual = 0
    samples: list[Transaction] = []
    for tx, decisive in _candidates(db, Matcher(db, rules), draft):
        matching += 1
        if len(samples) < SAMPLES:
            samples.append(tx)
        if decisive is not draft:
            earlier += 1
        elif _effect(draft, tx):
            changing += 1
        elif len(tx.parts) != 1 or (draft.category_id and tx.parts[0].category_source == "manual"):
            manual += 1
    return RulePreview(
        matching=matching, changing=changing, earlier=earlier, manual=manual, samples=to_out(db, principal, samples)
    )


def apply(db: Session, principal: Principal, rule_id: uuid.UUID, version: int) -> RuleApplied:
    """Regel nach ausdrücklicher Bestätigung auf vorhandene Buchungen anwenden."""
    rule = _get(db, principal, rule_id, version)
    if not rule.is_active:
        raise bad_request("Die Regel ist ausgeschaltet.")
    todo = [tx for tx, decisive in _candidates(db, Matcher(db), rule) if decisive is rule and _effect(rule, tx)]
    changed = {tx.id for tx in todo if _assign(rule, tx)}
    db.flush()
    if rule.transfer_account_id:
        transfers.match(db, todo, {tx.id: rule for tx in todo})
        # Mehrdeutige und früher abgelehnte Umbuchungen bleiben offen und zählen nicht als geändert
        changed |= {tx.id for tx in todo if tx.parts[0].transfer_id is not None}
    _audit(db, principal, "applied", rule, transactions=len(changed))
    db.commit()
    return RuleApplied(changed=len(changed))
