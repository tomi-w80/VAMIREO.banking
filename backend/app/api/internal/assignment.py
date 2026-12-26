"""Kategorien, Regeln und Umbuchungen. Die Prüfung je Konto erfolgt in app.authz.accounts (B-R-06)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.db.session import get_db
from app.schemas.accounts import VersionIn
from app.schemas.assignment import (
    ActiveIn,
    CategoryIn,
    CategoryList,
    CategoryUpdate,
    MergeIn,
    PairIn,
    ProposalOut,
    RuleApplied,
    RuleIn,
    RuleMove,
    RuleOut,
    RulePreview,
    RuleTest,
    RuleUpdate,
    SideOut,
    Tasks,
    TransferOverview,
    WaitingOut,
)
from app.services import categories, rules, transfers
from app.services import transactions as tx_svc

router = APIRouter(tags=["Zuordnung"])
_read = require_object_permission("accounts.read")
_write = require_object_permission("accounts.write")
_categories = require_object_permission("categories.manage")
_rules = require_object_permission("rules.manage")


# ------------------------------------------------------------------------------------------------- Kategorien


@router.get("/categories", response_model=CategoryList)
def list_categories(principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> CategoryList:
    return categories.list_categories(db, principal)


@router.post("/categories", response_model=CategoryList, status_code=201)
def create_category(
    body: CategoryIn, principal: Principal = Depends(_categories), db: Session = Depends(get_db)
) -> CategoryList:
    categories.create(db, principal, body)
    return categories.list_categories(db, principal)


@router.put("/categories/{category_id}", response_model=CategoryList)
def update_category(
    category_id: uuid.UUID,
    body: CategoryUpdate,
    principal: Principal = Depends(_categories),
    db: Session = Depends(get_db),
) -> CategoryList:
    data = CategoryIn.model_validate(body.model_dump(exclude={"version"}))
    categories.update_category(db, principal, category_id, body.version, data)
    return categories.list_categories(db, principal)


@router.put("/categories/{category_id}/active", response_model=CategoryList)
def set_category_active(
    category_id: uuid.UUID, body: ActiveIn, principal: Principal = Depends(_categories), db: Session = Depends(get_db)
) -> CategoryList:
    categories.set_active(db, principal, category_id, body.version, body.active)
    return categories.list_categories(db, principal)


@router.post("/categories/{category_id}/merge", response_model=CategoryList)
def merge_category(
    category_id: uuid.UUID, body: MergeIn, principal: Principal = Depends(_categories), db: Session = Depends(get_db)
) -> CategoryList:
    categories.merge(db, principal, category_id, body.version, body.target_id)
    return categories.list_categories(db, principal)


@router.delete("/categories/{category_id}", response_model=CategoryList)
def delete_category(
    category_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_categories),
    db: Session = Depends(get_db),
) -> CategoryList:
    categories.delete(db, principal, category_id, version)
    return categories.list_categories(db, principal)


# ------------------------------------------------------------------------------------------------- Regeln


@router.get("/rules", response_model=list[RuleOut])
def list_rules(principal: Principal = Depends(_rules), db: Session = Depends(get_db)) -> list[RuleOut]:
    return rules.list_rules(db, principal)


@router.post("/rules", response_model=RuleOut, status_code=201)
def create_rule(body: RuleIn, principal: Principal = Depends(_rules), db: Session = Depends(get_db)) -> RuleOut:
    rule_id = rules.create(db, principal, body)
    return next(r for r in rules.list_rules(db, principal) if r.id == rule_id)


@router.post("/rules/preview", response_model=RulePreview)
def preview_rule(body: RuleTest, principal: Principal = Depends(_rules), db: Session = Depends(get_db)) -> RulePreview:
    return rules.preview(db, principal, body.rule, body.rule_id)


@router.put("/rules/{rule_id}", response_model=RuleOut)
def update_rule(
    rule_id: uuid.UUID, body: RuleUpdate, principal: Principal = Depends(_rules), db: Session = Depends(get_db)
) -> RuleOut:
    rules.update(db, principal, rule_id, body.version, RuleIn.model_validate(body.model_dump(exclude={"version"})))
    return next(r for r in rules.list_rules(db, principal) if r.id == rule_id)


@router.post("/rules/{rule_id}/move", response_model=list[RuleOut])
def move_rule(
    rule_id: uuid.UUID, body: RuleMove, principal: Principal = Depends(_rules), db: Session = Depends(get_db)
) -> list[RuleOut]:
    rules.move(db, principal, rule_id, body.version, body.up)
    return rules.list_rules(db, principal)


@router.post("/rules/{rule_id}/apply", response_model=RuleApplied)
def apply_rule(
    rule_id: uuid.UUID, body: VersionIn, principal: Principal = Depends(_rules), db: Session = Depends(get_db)
) -> RuleApplied:
    return rules.apply(db, principal, rule_id, body.version)


@router.delete("/rules/{rule_id}", response_model=list[RuleOut])
def delete_rule(
    rule_id: uuid.UUID, version: int = Query(), principal: Principal = Depends(_rules), db: Session = Depends(get_db)
) -> list[RuleOut]:
    rules.delete(db, principal, rule_id, version)
    return rules.list_rules(db, principal)


# ------------------------------------------------------------------------------------------------- Umbuchungen


def _overview(db: Session, principal: Principal) -> TransferOverview:
    found = transfers.proposals(db, principal)
    waiting = transfers.waiting(db, principal)
    txs = {t.id: t for p in found for t in (p.out[1], p.into[1])} | {t.id: t for _, t in waiting}
    out = {t.id: t for t in tx_svc.to_out(db, principal, list(txs.values()))}
    editable = set(transfers.account_ids(db, principal, "edit", active=True))

    def side(pair: transfers.Found) -> SideOut:
        return SideOut(part_id=pair[0].id, part_amount=pair[0].amount, transaction=out[pair[1].id])

    items = []
    for part, tx in waiting:
        transfer = next(p.transfer for p in out[tx.id].parts if p.id == part.id)
        if transfer:
            items.append(
                WaitingOut(
                    transfer_id=transfer.id,
                    side=side((part, tx)),
                    account_id=transfer.account_id,
                    can_create=transfer.account_id in editable,
                )
            )
    return TransferOverview(
        proposals=[ProposalOut(out=side(p.out), into=side(p.into), reason=p.reason) for p in found], waiting=items
    )


@router.get("/transfers", response_model=TransferOverview)
def overview(principal: Principal = Depends(_write), db: Session = Depends(get_db)) -> TransferOverview:
    return _overview(db, principal)


@router.post("/transfers/link", response_model=TransferOverview)
def link(body: PairIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)) -> TransferOverview:
    transfers.link(db, principal, body.part_id, body.other_part_id)
    return _overview(db, principal)


@router.post("/transfers/reject", response_model=TransferOverview)
def reject(body: PairIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)) -> TransferOverview:
    transfers.reject(db, principal, body.part_id, body.other_part_id)
    return _overview(db, principal)


@router.post("/transfers/{transfer_id}/counter", response_model=TransferOverview)
def add_counter(
    transfer_id: uuid.UUID, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> TransferOverview:
    transfers.add_counter(db, principal, transfer_id)
    return _overview(db, principal)


@router.delete("/transfers/{transfer_id}", response_model=TransferOverview)
def dissolve(
    transfer_id: uuid.UUID, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> TransferOverview:
    transfers.dissolve(db, principal, transfer_id)
    return _overview(db, principal)


@router.get("/tasks", response_model=Tasks)
def tasks(principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> Tasks:
    """Offene Zuordnungen; wer nichts bearbeiten darf, hat keine Aufgaben."""
    if not principal.holds("accounts.write") or not transfers.account_ids(db, principal, "edit", active=True):
        return Tasks(unassigned=0, proposals=0, waiting=0)
    page = tx_svc.list_transactions(
        db, principal, account_id=None, q=None, date_from=None, date_to=None, direction=None, import_id=None,
        category="none", transfer=None, amount_min=None, amount_max=None, offset=0, limit=1,
    )  # fmt: skip
    return Tasks(
        unassigned=page.total,
        proposals=len(transfers.proposals(db, principal)),
        waiting=len(transfers.waiting(db, principal)),
    )
