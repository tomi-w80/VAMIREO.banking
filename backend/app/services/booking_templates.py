"""Wiederkehrende Buchungen als Vorlage (B-I-33).

Automatische Vorlagen bucht der Hintergrunddienst mit den aktuellen Rechten der Person, die sie zuletzt gespeichert hat.
Alle anderen erscheinen am Termin als fällig. Eine Vorlage sieht nur, wer alle beteiligten Konten sieht (B-U-07).
"""

import logging
import uuid
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404
from app.authz.principal import Principal, load_principal
from app.core.errors import AppError, bad_request, conflict, not_found
from app.core.time import berlin_today
from app.domain import schedule
from app.models import BookingTemplate, Transaction, User
from app.schemas.transactions import TemplateBookIn, TemplateIn, TemplateOut, TransactionCreate, TransferIn
from app.services import audit, categories, notices, tags, transactions, transfers

log = logging.getLogger(__name__)
LINK = "/buchungen/vorlagen"
#: So viele versäumte Termine je Vorlage und Durchlauf, etwa nach einem längeren Stillstand des Servers
CATCH_UP = 60


def _out(t: BookingTemplate, editable: set[uuid.UUID]) -> TemplateOut:
    out = TemplateOut.model_validate(t)
    out.due = t.is_active and t.next_date is not None and t.next_date <= berlin_today()
    out.editable = {t.account_id, t.counter_account_id or t.account_id} <= editable
    return out


def list_templates(db: Session, principal: Principal) -> list[TemplateOut]:
    ids = transfers.account_ids(db, principal)
    editable = set(transfers.account_ids(db, principal, "edit"))
    t = BookingTemplate
    stmt = select(t).where(
        t.account_id.in_(ids), or_(t.counter_account_id.is_(None), t.counter_account_id.in_(ids))
    )  # fmt: skip
    return [_out(row, editable) for row in db.scalars(stmt.order_by(t.next_date.nulls_last(), t.id))]


def due(db: Session, principal: Principal) -> int:
    return sum(t.due and t.editable and not t.automatic for t in list_templates(db, principal))


def _get(db: Session, principal: Principal, template_id: uuid.UUID, version: int) -> BookingTemplate:
    t = db.get(BookingTemplate, template_id, with_for_update=True, populate_existing=True)
    visible = set(transfers.account_ids(db, principal))
    if t is None or not {t.account_id, t.counter_account_id or t.account_id} <= visible:
        raise not_found()
    for account_id in filter(None, (t.account_id, t.counter_account_id)):
        account_or_404(db, principal, account_id, "edit")
    if t.version != version:
        raise conflict(extra={"current_version": t.version})
    return t


def _check(db: Session, principal: Principal, data: TemplateIn, current: BookingTemplate | None) -> None:
    for account_id in filter(None, (data.account_id, data.counter_account_id)):
        account, _ = account_or_404(db, principal, account_id, "edit")
        if data.is_active:
            transactions.require_active(account)
    categories.assignable(db, data.category_id, current.category_id if current else None)
    if data.next_date > schedule.add_months(berlin_today(), 24):
        raise bad_request("Der nächste Termin darf höchstens zwei Jahre entfernt sein.", {"next_date": "Zu weit"})
    if data.next_date < schedule.add_months(berlin_today(), -12):
        raise bad_request("Der nächste Termin darf höchstens ein Jahr zurückliegen.", {"next_date": "Zu früh"})


def _record(db: Session, principal: Principal, action: str, t: BookingTemplate) -> None:
    audit.record(
        db,
        f"template.{action}",
        principal.actor,
        object_type="booking_template",
        object_id=t.id,
        details={"account_id": str(t.account_id)},
    )


def create(db: Session, principal: Principal, data: TemplateIn) -> uuid.UUID:
    _check(db, principal, data, None)
    values = data.model_dump() | {"tags": tags.known_spelling(db, principal, data.tags)}
    t = BookingTemplate(**values, first_date=data.next_date, user_id=principal.user.id)
    db.add(t)
    db.flush()
    _record(db, principal, "created", t)
    db.commit()
    return t.id


def update(db: Session, principal: Principal, template_id: uuid.UUID, version: int, data: TemplateIn) -> None:
    t = _get(db, principal, template_id, version)
    _check(db, principal, data, t)
    if (data.next_date, data.interval) != (t.next_date, t.interval):
        t.first_date = data.next_date
    values = data.model_dump() | {"tags": tags.known_spelling(db, principal, data.tags)}
    for k, v in values.items():
        setattr(t, k, v)
    t.user_id = principal.user.id
    _record(db, principal, "updated", t)
    db.commit()


def delete(db: Session, principal: Principal, template_id: uuid.UUID, version: int) -> None:
    """Schon gebuchte Umsätze bleiben bestehen."""
    t = _get(db, principal, template_id, version)
    _record(db, principal, "deleted", t)
    db.delete(t)
    db.commit()


def _advance(t: BookingTemplate) -> None:
    if t.next_date is None:
        return
    following = schedule.following(t.first_date, t.interval, t.next_date)
    t.next_date = None if t.end_date and following > t.end_date else following


def _book(
    db: Session, principal: Principal, t: BookingTemplate, day: date, data: TemplateBookIn | None = None
) -> Transaction:
    categories_ok = t.category_id
    try:
        categories.assignable(db, t.category_id)
    except AppError:
        # Inzwischen deaktiviert: Die Buchung ist wichtiger als ihre Kategorie
        categories_ok = None
    return transactions.add(
        db,
        principal,
        TransactionCreate(
            account_id=t.account_id,
            booking_date=(data and data.booking_date) or day,
            amount=(data and data.amount) or t.amount,
            counterparty_name=t.counterparty_name,
            purpose=t.purpose,
            note=t.note,
            tags=t.tags,
            category_id=categories_ok,
            transfer=TransferIn(account_id=t.counter_account_id, create=True) if t.counter_account_id else None,
        ),
    )


def _due_date(t: BookingTemplate) -> date:
    if not t.is_active or t.next_date is None or t.next_date > berlin_today():
        raise bad_request("Für diese Vorlage ist kein Termin fällig.")
    return t.next_date


def book(db: Session, principal: Principal, template_id: uuid.UUID, data: TemplateBookIn) -> uuid.UUID:
    t = _get(db, principal, template_id, data.version)
    if data.booking_date and data.booking_date > berlin_today():
        raise bad_request("Das Datum darf nicht in der Zukunft liegen.", {"booking_date": "Liegt in der Zukunft"})
    if data.amount is not None and (data.amount == 0 or (data.amount < 0) != (t.amount < 0)):
        raise bad_request("Bitte einen Betrag mit derselben Richtung wie in der Vorlage angeben.", {"amount": "Prüfen"})
    tx = _book(db, principal, t, _due_date(t), data)
    _advance(t)
    db.commit()
    return tx.id


def skip(db: Session, principal: Principal, template_id: uuid.UUID, version: int) -> None:
    """Termin auslassen."""
    t = _get(db, principal, template_id, version)
    _due_date(t)
    _advance(t)
    _record(db, principal, "skipped", t)
    db.commit()


def run_due(db: Session) -> dict[str, int]:
    """Fällige Termine buchen oder melden. Ein Fehler bei einer Vorlage hält die übrigen nicht auf."""
    counts = {"booked": 0, "failed": 0, "reported": 0}
    t = BookingTemplate
    wanted = select(t.id).where(t.is_active.is_(True), t.next_date <= berlin_today()).order_by(t.next_date, t.id)
    for template_id in db.scalars(wanted).all():
        try:
            for _ in range(CATCH_UP):
                if not _run_one(db, template_id, counts):
                    break
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            counts["failed"] += 1
            if not isinstance(exc, AppError):
                log.exception("Vorlage konnte nicht gebucht werden", extra={"template_id": str(template_id)})
            _report(db, template_id, "template_failed")
    return counts


def _run_one(db: Session, template_id: uuid.UUID, counts: dict[str, int]) -> bool:
    """Einen Termin bearbeiten; ``True``: Es kann noch einer fällig sein."""
    t = db.get(BookingTemplate, template_id, with_for_update={"skip_locked": True}, populate_existing=True)
    if t is None or not t.is_active or t.next_date is None or t.next_date > berlin_today():
        db.rollback()
        return False
    if not t.automatic:
        db.rollback()
        counts["reported"] += _report(db, template_id, "template_due")
        return False
    user = db.get(User, t.user_id) if t.user_id else None
    if user is None or not user.is_active:
        raise bad_request("Die Person, mit deren Rechten gebucht wird, ist nicht mehr aktiv.")
    principal = load_principal(db, user)
    for account_id in filter(None, (t.account_id, t.counter_account_id)):
        account_or_404(db, principal, account_id, "edit")
    _book(db, principal, t, t.next_date)
    _advance(t)
    db.commit()
    counts["booked"] += 1
    return True


def _report(db: Session, template_id: uuid.UUID, kind: str) -> int:
    t = db.get(BookingTemplate, template_id)
    if t is None or t.user_id is None:
        return 0
    notices.send(db, t.user_id, kind, f"{t.id}:{t.next_date}", LINK)
    db.commit()
    return 1
