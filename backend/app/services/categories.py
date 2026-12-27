"""Gemeinsame Kategorien des Haushalts (B-C-02, B-C-03)."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.accounts import sees_all, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.models import Account, BookingTemplate, Budget, Category, Rule, Transaction, TransactionPart
from app.schemas.assignment import CategoryIn, CategoryList, CategoryOut
from app.services import audit


def list_categories(db: Session, principal: Principal) -> CategoryList:
    """Alle Kategorien mit der Zahl der Buchungen auf Konten, die die Person sieht (B-C-03, B-R-06)."""
    visible = visible_accounts(principal).with_only_columns(Account.id)
    counts = dict(
        db.execute(
            select(TransactionPart.category_id, func.count(TransactionPart.transaction_id.distinct()))
            .join(Transaction, Transaction.id == TransactionPart.transaction_id)
            .where(Transaction.account_id.in_(visible), TransactionPart.category_id.is_not(None))
            .group_by(TransactionPart.category_id)
        )
        .tuples()
        .all()
    )
    items = db.scalars(select(Category).order_by(func.lower(Category.name), Category.id))
    return CategoryList(
        categories=[
            CategoryOut.model_validate(
                {
                    **{f: getattr(c, f) for f in (*CategoryIn.model_fields, "id", "is_active", "version")},
                    "transactions": counts.get(c.id, 0),
                }
            )
            for c in items
        ],
        complete=sees_all(principal.permissions),
    )


def full_names(db: Session) -> dict[uuid.UUID, str]:
    """Kennung → „Hauptkategorie › Unterkategorie“."""
    found = {c.id: c for c in db.scalars(select(Category))}
    return {i: f"{found[c.parent_id].name} › {c.name}" if c.parent_id else c.name for i, c in found.items()}


def assignable(db: Session, category_id: uuid.UUID | None, current: uuid.UUID | None = None) -> None:
    """Prüft, ob eine Kategorie neu vergeben werden darf. Bereits gesetzte dürfen auch deaktiviert bleiben."""
    if category_id is None or category_id == current:
        return
    category = db.get(Category, category_id)
    if category is None:
        raise bad_request("Diese Kategorie gibt es nicht mehr.", {"category_id": "Bitte neu wählen"})
    if not category.is_active:
        raise bad_request(f"Die Kategorie „{category.name}“ ist deaktiviert.", {"category_id": "Deaktiviert"})


def _children(db: Session, category_id: uuid.UUID) -> list[Category]:
    return list(db.scalars(select(Category).where(Category.parent_id == category_id)))


def _get(db: Session, category_id: uuid.UUID, version: int) -> Category:
    # Der Baum ist klein: Änderungen laufen nacheinander, sonst entstünde nebenbei eine dritte Ebene
    db.execute(select(Category.id).order_by(Category.id).with_for_update())
    category = db.get(Category, category_id, populate_existing=True)
    if category is None:
        raise not_found()
    if category.version != version:
        raise conflict(extra={"current_version": category.version})
    return category


def _check_parent(db: Session, parent_id: uuid.UUID | None, category: Category | None) -> None:
    if parent_id is None:
        return
    parent = db.get(Category, parent_id)
    if parent is None or parent.parent_id is not None or (category and parent.id == category.id):
        raise bad_request("Bitte eine Hauptkategorie wählen.", {"parent_id": "Keine Hauptkategorie"})
    if not parent.is_active and (category is None or category.is_active):
        raise bad_request(f"Die Hauptkategorie „{parent.name}“ ist deaktiviert.", {"parent_id": "Deaktiviert"})
    if category and _children(db, category.id):
        raise bad_request(
            "Diese Kategorie hat Unterkategorien und kann deshalb nicht selbst Unterkategorie werden.",
            {"parent_id": "Nicht möglich"},
        )


def _save(db: Session, principal: Principal, action: str, category: Category) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "uq_categories_name" in str(exc.orig):
            raise bad_request("Diese Bezeichnung gibt es hier schon.", {"name": "Bereits vorhanden"}) from None
        raise
    audit.record(db, f"category.{action}", principal.actor, object_type="category", object_id=category.id)
    db.commit()


def create(db: Session, principal: Principal, data: CategoryIn) -> uuid.UUID:
    _check_parent(db, data.parent_id, None)
    category = Category(**data.model_dump())
    db.add(category)
    _save(db, principal, "created", category)
    return category.id


def update_category(db: Session, principal: Principal, category_id: uuid.UUID, version: int, data: CategoryIn) -> None:
    category = _get(db, category_id, version)
    if data.parent_id != category.parent_id:
        _check_parent(db, data.parent_id, category)
    for k, v in data.model_dump().items():
        setattr(category, k, v)
    _save(db, principal, "updated", category)


def set_active(db: Session, principal: Principal, category_id: uuid.UUID, version: int, active: bool) -> None:
    """Deaktivierte Kategorien bleiben an vorhandenen Buchungen, sind aber nicht mehr wählbar."""
    category = _get(db, category_id, version)
    if active and category.parent_id and not db.get_one(Category, category.parent_id).is_active:
        raise bad_request("Bitte aktivieren Sie zuerst die Hauptkategorie.")
    category.is_active = active
    if not active:
        for child in _children(db, category.id):
            child.is_active = False
    _save(db, principal, "activated" if active else "deactivated", category)


def _move_budgets(db: Session, source: uuid.UUID, target: uuid.UUID) -> None:
    """Budgets übernehmen, soweit das Ziel im Haushalt oder bei derselben Person noch keine hat."""
    taken = set(db.scalars(select(Budget.user_id).where(Budget.category_id == target).distinct()))
    for b in db.scalars(select(Budget).where(Budget.category_id == source)).all():
        if b.user_id in taken:
            db.delete(b)
        else:
            b.category_id = target
    db.flush()


def _absorb(db: Session, source: Category, target: Category) -> None:
    for child in _children(db, source.id):
        twin = next((c for c in _children(db, target.id) if c.name.lower() == child.name.lower()), None)
        if twin:
            _absorb(db, child, twin)
        else:
            child.parent_id = target.id
            db.flush()
    for model in (TransactionPart, Rule, BookingTemplate):
        db.execute(
            update(model)
            .where(model.category_id == source.id)
            .values(category_id=target.id)
            .execution_options(synchronize_session=False)
        )
    _move_budgets(db, source.id, target.id)
    db.delete(source)
    db.flush()


def merge(db: Session, principal: Principal, category_id: uuid.UUID, version: int, target_id: uuid.UUID) -> None:
    """Alle Zuordnungen und Regeln auf eine andere Kategorie übertragen, danach die alte entfernen (B-C-03)."""
    source = _get(db, category_id, version)
    target = db.get(Category, target_id)
    if target is None or target.id == source.id:
        raise bad_request("Bitte eine andere Kategorie als Ziel wählen.", {"target_id": "Bitte wählen"})
    if not target.is_active:
        raise bad_request("Die Zielkategorie ist deaktiviert.", {"target_id": "Deaktiviert"})
    if target.parent_id is not None and _children(db, source.id):
        raise bad_request(
            "Eine Hauptkategorie mit Unterkategorien lässt sich nur mit einer anderen Hauptkategorie zusammenführen.",
            {"target_id": "Bitte eine Hauptkategorie wählen"},
        )
    _absorb(db, source, target)
    audit.record(
        db,
        "category.merged",
        principal.actor,
        object_type="category",
        object_id=target.id,
        details={"merged_id": str(category_id)},
    )
    db.commit()


def delete(db: Session, principal: Principal, category_id: uuid.UUID, version: int) -> None:
    """Nur unbenutzte Kategorien; benutzte werden zusammengeführt oder deaktiviert."""
    category = _get(db, category_id, version)
    used = (
        _children(db, category.id)
        or db.scalar(select(TransactionPart.id).where(TransactionPart.category_id == category.id).limit(1))
        or db.scalar(select(Rule.id).where(Rule.category_id == category.id).limit(1))
        or db.scalar(select(BookingTemplate.id).where(BookingTemplate.category_id == category.id).limit(1))
    )
    if used:
        raise bad_request(
            "Diese Kategorie kann nicht gelöscht werden. Führen Sie sie mit einer anderen zusammen oder "
            "deaktivieren Sie sie."
        )
    db.delete(category)
    audit.record(db, "category.deleted", principal.actor, object_type="category", object_id=category.id)
    db.commit()
