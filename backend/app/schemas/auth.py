import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORM


class LoginRequest(BaseModel):
    # „auto“: ein Formular, die Anwendung erkennt die Kontoart (TA-A02)
    account_type: Literal["auto", "ldap", "local"] = "auto"
    username: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=1, max_length=512)


class GrantOut(BaseModel):
    role_key: str
    role_name: str
    scope_type: str


class MeUser(ORM):
    id: uuid.UUID
    username: str
    first_name: str
    last_name: str
    display_name: str
    email: str | None
    account_type: str
    mfa_enabled: bool
    must_change_password: bool


class AppLink(BaseModel):
    key: str
    label: str
    url: str


class WorkspaceOut(BaseModel):
    """Angaben für Kopfzeile und App-Umschalter (nur bei vollständiger Anmeldung)."""

    organization_name: str
    app_links: list[AppLink]
    avatar_url: str | None


class MeOut(BaseModel):
    user: MeUser
    csrf_token: str
    session_stage: Literal["full", "mfa_required", "mfa_setup_required", "password_change_required"]
    permissions: list[str]
    grants: list[GrantOut]
    has_business_role: bool
    workspace: WorkspaceOut | None = None


class MfaCode(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class PasskeyOut(ORM):
    id: uuid.UUID
    name: str
    host: str
    synced: bool
    created_at: datetime
    last_used_at: datetime | None


class PasskeysOut(BaseModel):
    """``host``: Adresse, unter der sich Geräte einrichten lassen; ``None``, solange keine geeignete eingetragen ist."""

    host: str | None
    allowed: bool
    items: list[PasskeyOut]


class PasskeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    credential: dict[str, Any]

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Bitte einen Namen angeben")
        return v


class PasskeyLogin(BaseModel):
    credential: dict[str, Any]


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=1, max_length=512)
