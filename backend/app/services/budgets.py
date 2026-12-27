"""Budgets je Kategorie und Monat (B-A-06).

Wer alle Konten sieht, arbeitet mit den gemeinsamen Budgets des Haushalts. Alle anderen haben eigene Budgets, die nur
die ihnen zugeordneten Konten zählen und die niemand sonst sieht.
"""

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authz.accounts import sees_all
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict
from app.domain import periods
from app.models import Budget, Category
from app.schemas.reports import BudgetIn, BudgetList, BudgetOut
from app.services import audit, categories, reports

ZERO = reports.ZERO


def owner(principal: Principal) -> uuid.UUID | None:
    return None if sees_all(principal.permissions) else principal.user.id


def _effective(db: Session, owner_id: uuid.UUID | None, month: date) -> dict[uuid.UUID, Budget]:
    stmt = (
        select(Budget)
        .where(Budget.user_id.is_(None) if owner_id is None else Budget.user_id == owner_id, Budget.month <= month)
        .distinct(Budget.category_id)
        .order_by(Budget.category_id, Budget.month.desc())
    )
    return {b.category_id: b for b in db.scalars(stmt) if b.amount is not None}


def budgets(db: Session, principal: Principal, month: date) -> BudgetList:
    month = periods.month_start(month)
    accounts = reports.choose(db, principal, ())
    owner_id = owner(principal)
    active = _effective(db, owner_id, month)
    spent = reports.spent(db, [a.id for a in accounts], month, periods.month_end(month)) if active else {}
    parents = dict(db.execute(select(Category.id, Category.parent_id)).tuples().all())
    items = []
    total = total_spent = ZERO
    for category_id, b in active.items():
        amount = b.amount or ZERO
        used = spent.get(category_id, ZERO) + sum((v for c, v in spent.items() if parents.get(c) == category_id), ZERO)
        used = max(used, ZERO)
        items.append(
            BudgetOut(
                category_id=category_id, amount=amount, spent=used, remaining=amount - used,
                exceeded=used > amount, since=b.month,
            )
        )  # fmt: skip
        if parents.get(category_id) not in active:
            total += amount
            total_spent += used
    return BudgetList(
        month=month,
        household=owner_id is None,
        can_edit=principal.holds("budgets.manage"),
        accounts=reports.accounts_out(accounts),
        items=items,
        total=total,
        total_spent=total_spent,
    )


def save(db: Session, principal: Principal, data: BudgetIn) -> None:
    """Betrag ab einem Monat setzen oder beenden. Frühere Monate bleiben, spätere Festlegungen ebenfalls."""
    owner_id = owner(principal)
    # Änderungen nacheinander, sonst sähen zwei Personen denselben alten Stand
    db.execute(select(func.pg_advisory_xact_lock(1_112_426_060)))
    current = _effective(db, owner_id, data.month).get(data.category_id)
    if (current.amount if current else None) != data.expected:
        raise conflict()
    if data.amount is not None and current is None:
        categories.assignable(db, data.category_id)
        category = db.get_one(Category, data.category_id)
        if category.direction == "in":
            raise bad_request("Budgets gelten für Ausgaben, nicht für Einnahmen.", {"category_id": "Keine Ausgabe"})
    if (current.amount if current else None) == data.amount:
        return
    same = [Budget.user_id.is_(None) if owner_id is None else Budget.user_id == owner_id]
    exact = db.scalar(select(Budget).where(*same, Budget.category_id == data.category_id, Budget.month == data.month))
    if exact:
        exact.amount = data.amount
    else:
        exact = Budget(user_id=owner_id, category_id=data.category_id, month=data.month, amount=data.amount)
        db.add(exact)
    db.flush()
    audit.record(
        db,
        "budget.changed" if data.amount is not None else "budget.ended",
        principal.actor,
        object_type="budget",
        object_id=exact.id,
        details={"category_id": str(data.category_id), "month": data.month.isoformat(), "household": owner_id is None},
    )
    db.commit()


def exceeded(db: Session, principal: Principal, month: date) -> list[uuid.UUID]:
    return [b.category_id for b in budgets(db, principal, month).items if b.exceeded]
