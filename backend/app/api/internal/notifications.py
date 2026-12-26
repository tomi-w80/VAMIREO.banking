"""Benachrichtigungen der angemeldeten Person (Glocke in der Kopfzeile, TA-K03, TA-BN01)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.authn.deps import authenticated
from app.authz.principal import Principal
from app.core.errors import not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import Notification, NotificationPreference
from app.services import bank_notices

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


class PreferenceIn(BaseModel):
    email: bool


@router.get("/notifications/preferences", response_model=list[PreferenceOut])
def preferences(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[PreferenceOut]:
    """Arten der Benachrichtigung, die zusätzlich per E-Mail kommen können (B-N-01, TA-K04)."""
    if "connections.manage" not in principal.permissions:
        return []
    chosen = dict(
        db.execute(
            select(NotificationPreference.type, NotificationPreference.email).where(
                NotificationPreference.user_id == principal.user.id
            )
        )
        .tuples()
        .all()
    )
    return [
        PreferenceOut(type=t, label=label, email=chosen.get(t, False)) for t, (label, _) in bank_notices.TYPES.items()
    ]


@router.put("/notifications/preferences/{type}", status_code=204)
def set_preference(
    type: str, body: PreferenceIn, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> None:
    if type not in bank_notices.TYPES:
        raise not_found()
    db.merge(NotificationPreference(user_id=principal.user.id, type=type, email=body.email))
    db.commit()
