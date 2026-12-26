"""Stammdaten des Haushalts (TA-O01, B-R-01). Ein Haushalt je Installation.

Die Angaben liegen als versionierter Eintrag in `settings` (Schlüssel ``organization``). Öffentlich bzw.
in der Kopfzeile erscheinen nur Name und Kurzname.
"""

import re
import uuid
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.models import Setting

_KEY = "organization"
DEFAULT_NAME = "Mein Haushalt"


def _blank(v: object) -> object:
    return (" ".join(v.split()) or None) if isinstance(v, str) else v


class Organization(BaseModel):
    name: str = Field(default=DEFAULT_NAME, min_length=1, max_length=200)
    short_name: str | None = Field(default=None, max_length=60)
    street: str | None = Field(default=None, max_length=300)
    postal_code: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=200)
    country: str = Field(default="DE", pattern=r"^[A-Z]{2}$")
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    website: str | None = Field(default=None, max_length=200)

    @field_validator("short_name", "street", "postal_code", "city", "phone", "website", "email", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return _blank(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Bitte den Namen des Haushalts angeben")
        return v

    @field_validator("website")
    @classmethod
    def _website(cls, v: str | None) -> str | None:
        if v and not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:[0-9]{1,5})?(/[^\s<>\"]*)?", v):
            raise ValueError("Adresse im Format https://www.beispiel.de angeben")
        return v


def get_organization(db: Session) -> Organization:
    row = db.get(Setting, _KEY)
    data: dict[str, Any] = row.value if row and isinstance(row.value, dict) else {}
    return Organization.model_validate(data)


def get_organization_version(db: Session) -> int:
    row = db.get(Setting, _KEY)
    return row.version if row else 0


def save_organization(db: Session, new: Organization, user_id: uuid.UUID | None) -> Setting:
    row = db.get(Setting, _KEY)
    if row is None:
        row = Setting(key=_KEY, value=new.model_dump(mode="json"), updated_by=user_id)
        db.add(row)
    else:
        row.value = new.model_dump(mode="json")
        row.updated_by = user_id
    db.flush()
    return row


def display_name(db: Session) -> str:
    org = get_organization(db)
    return org.short_name or org.name
