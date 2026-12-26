"""Bankabruf: Bankenliste, Zugänge, Abrufe. PIN, TAN und Kennung werden nie ausgegeben (B-F-09, B-F-10)."""

import ipaddress
import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, field_validator

from app.schemas.accounts import AccountType
from app.schemas.common import ORM


def _squeeze(v: object) -> object:
    return (" ".join(v.split()) or None) if isinstance(v, str) else v


def _bank_url(v: str) -> str:
    """Nur https zu einem öffentlichen Namen: keine internen Dienste, keine IP-Adressen (B-G-06)."""
    v = v.strip()
    try:
        parts = urlsplit(v)
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        raise ValueError("Die Adresse ist ungültig") from None
    if parts.scheme != "https" or parts.username or parts.password or parts.fragment or port not in (None, 443):
        raise ValueError("Bitte eine Adresse angeben, die mit https:// beginnt")
    try:
        ipaddress.ip_address(host)
        raise ValueError("Bitte einen Namen statt einer IP-Adresse angeben")
    except ValueError as exc:
        if "statt einer" in str(exc):
            raise
    if not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host) or host.endswith(
        (".local", ".internal", ".localhost", ".lan")
    ):
        raise ValueError("Bitte den vollständigen öffentlichen Namen des Servers angeben")
    return v


class BankIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    blz: str = Field(pattern=r"^[0-9]{8}$")
    bic: str | None = Field(default=None, pattern=r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")
    url: Annotated[str, Field(max_length=200), AfterValidator(_bank_url)]
    login_label: str = Field(default="Anmeldename", min_length=1, max_length=60)
    hint: str | None = Field(default=None, max_length=500)
    is_active: bool = True

    @field_validator("name", "login_label", "hint", mode="before")
    @classmethod
    def _text(cls, v: object) -> object:
        return _squeeze(v)

    @field_validator("bic", mode="before")
    @classmethod
    def _bic(cls, v: object) -> object:
        return (v.replace(" ", "").upper() or None) if isinstance(v, str) else v


class BankUpdate(BankIn):
    # Bei der Simulationsbank ist die Adresse leer
    url: Annotated[str, Field(max_length=200), AfterValidator(lambda v: _bank_url(v) if v else v)]
    version: int


class BankAdminOut(ORM):
    id: uuid.UUID
    kind: str
    name: str
    blz: str
    bic: str | None
    url: str
    login_label: str
    hint: str | None
    is_active: bool
    connections: int
    version: int


class BankingSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    # None = unverändert, "" = löschen
    product: str | None = Field(default=None, max_length=25, pattern=r"^[A-Za-z0-9]*$")
    simulation: bool


class BankingSettingsOut(BaseModel):
    product_set: bool
    product_masked: str | None
    simulation: bool
    version: int


class BankOut(BaseModel):
    """Bank zur Auswahl beim Einrichten eines Zugangs."""

    id: uuid.UUID
    name: str
    blz: str
    login_label: str
    hint: str | None
    simulation: bool
    # Falsch: Es fehlt noch die FinTS-Produktnummer
    ready: bool


Login = Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f\x7f]+$")]
ClockTime = Annotated[str, Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]


class ConnectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bank_id: uuid.UUID
    name: str | None = Field(default=None, max_length=100)
    login: Login
    customer: Login | None = None

    _clean = field_validator("name", mode="before")(_squeeze)
    _strip = field_validator("login", "customer", mode="before")(
        lambda v: (v.strip() or None) if isinstance(v, str) else v
    )


class ConnectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    name: str = Field(min_length=1, max_length=100)
    # None = unverändert
    login: Login | None = None
    customer: Login | None = None
    schedule: list[ClockTime] = Field(max_length=4)
    # Verfahren und Gerät beim nächsten Abruf neu wählen
    reset_method: bool = False

    _clean = field_validator("name", mode="before")(_squeeze)

    @field_validator("schedule")
    @classmethod
    def _schedule(cls, v: list[str]) -> list[str]:
        return sorted(set(v))


class AccountRef(BaseModel):
    id: uuid.UUID
    name: str


class ConnectionAccountOut(BaseModel):
    id: uuid.UUID
    iban: str | None
    product: str | None
    holder: str | None
    type: AccountType
    can_balance: bool
    can_transactions: bool
    # open = noch zu entscheiden (B-F-04)
    state: Literal["open", "linked", "ignored"]
    account: AccountRef | None
    # Sichtbares Konto mit derselben IBAN, das sich verbinden lässt
    suggestion: AccountRef | None
    missing: bool
    last_success_at: datetime | None


class ConnectionOut(BaseModel):
    id: uuid.UUID
    name: str
    bank_name: str
    login_label: str
    simulation: bool
    owner_name: str
    is_own: bool
    status: Literal["new", "active", "halted"]
    halt_message: str | None
    approval_needed: bool
    last_success_at: datetime | None
    schedule: list[str]
    accounts: list[ConnectionAccountOut]
    # Nur für die Person, der der Zugang gehört
    login_masked: str | None = None
    pin_saved: bool = False
    tan_method: str | None = None
    tan_medium: str | None = None
    open_run: uuid.UUID | None = None
    version: int


class AccountDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["create", "link", "ignore", "reset"]
    name: str | None = Field(default=None, max_length=100)
    account_id: uuid.UUID | None = None

    _clean = field_validator("name", mode="before")(_squeeze)


class SyncIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Nur dieses Konto abrufen (B-F-05)
    account_id: uuid.UUID | None = None


class ChoiceOut(BaseModel):
    value: str
    label: str


class PromptOut(BaseModel):
    id: uuid.UUID
    kind: Literal["pin", "method", "medium", "confirm", "tan"]
    text: str
    choices: list[ChoiceOut]
    image: str | None
    method: str | None
    expires_at: datetime


class ResultOut(BaseModel):
    label: str
    status: Literal["ok", "failed", "skipped"]
    message: str | None
    messages: list[str]
    new: int
    merged: int
    known: int
    pending: int
    balance: Decimal | None
    balance_date: date | None


class RunOut(BaseModel):
    id: uuid.UUID
    connection_id: uuid.UUID
    connection_name: str
    simulation: bool
    trigger: Literal["setup", "manual", "schedule"]
    status: Literal["queued", "running", "waiting", "done", "partial", "failed", "approval", "cancelled", "expired"]
    prompt: PromptOut | None
    message: str | None
    bank_codes: list[str]
    created_at: datetime
    finished_at: datetime | None
    results: list[ResultOut]


class AnswerIn(BaseModel):
    """Antwort auf eine Rückfrage. ``SecretStr`` hält den Wert aus Fehlermeldungen und Protokollen heraus."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    prompt_id: uuid.UUID
    value: SecretStr = Field(min_length=1, max_length=99)
    save: bool = False
