"""Benachrichtigungen der angemeldeten Person (Glocke in der Kopfzeile, TA-K03, TA-BN01)."""

import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.authn.deps import authenticated
from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import Notification, NotificationPreference
from app.schemas.accounts import Money
from app.services import notices

router = APIRouter(tags=["Benachrichtigungen"])
_user = authenticated()


class NotificationOut(BaseModel):
    id: uuid.UUID
    type: str
    text: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[NotificationOut]:
    rows = db.execute(
        select(Notification)
        .where(Notification.user_id == principal.user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
    ).scalars()
    return [NotificationOut.model_validate(n, from_attributes=True) for n in rows]


@router.post("/notifications/read", status_code=204)
def mark_read(
    ids: list[uuid.UUID] | None = None, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> None:
    stmt = update(Notification).where(Notification.user_id == principal.user.id, Notification.read_at.is_(None))
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    db.execute(stmt.values(read_at=utcnow()))
    db.commit()


class PreferenceOut(BaseModel):
    type: str
    label: str
    email: bool
    # Einstellbare Hinweise (B-N-02) lassen sich ganz abschalten
    optional: bool
    enabled: bool
    # „Hohe Abbuchung“: ab diesem Betrag; ohne Betrag kein Hinweis
    amount: Decimal | None


class PreferenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: bool
    enabled: bool = True
    amount: Money | None = Field(default=None, gt=0)


def _types(principal: Principal) -> list[str]:
    """Arten, die diese Person betreffen können."""
    bank, own = principal.holds("connections.manage"), principal.holds("accounts.read")
    return [t for t in notices.TYPES if (own if t in notices.OPTIONAL else bank)]


@router.get("/notifications/preferences", response_model=list[PreferenceOut])
def preferences(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[PreferenceOut]:
    """Arten der Benachrichtigung mit Einstellungen (B-N-01, B-N-02, TA-K04)."""
    stmt = select(NotificationPreference).where(NotificationPreference.user_id == principal.user.id)
    chosen = {p.type: p for p in db.scalars(stmt)}
    out = []
    for t in _types(principal):
        p = chosen.get(t)
        out.append(
            PreferenceOut(
                type=t,
                label=notices.TYPES[t][0],
                email=p.email if p else False,
                optional=t in notices.OPTIONAL,
                enabled=p.enabled if p else True,
                amount=p.amount if p else None,
            )
        )
    return out


@router.put("/notifications/preferences/{type}", status_code=204)
def set_preference(
    type: str, body: PreferenceIn, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> None:
    if type not in _types(principal):
        raise not_found()
    if (not body.enabled and type not in notices.OPTIONAL) or (body.amount is not None and type != "large_debit"):
        raise bad_request("Diese Einstellung gibt es für diesen Hinweis nicht.")
    row = db.get(NotificationPreference, (principal.user.id, type))
    if row is None:
        row = NotificationPreference(user_id=principal.user.id, type=type)
        db.add(row)
    if type == "large_debit" and (body.amount != row.amount or body.enabled != row.enabled):
        # Ab jetzt: Bereits vorhandene Buchungen melden wir nicht nachträglich
        row.since = utcnow()
    row.email, row.enabled, row.amount = body.email, body.enabled, body.amount
    db.commit()
