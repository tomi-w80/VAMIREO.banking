import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.core.time import berlin_today
from app.domain import iban as iban_rules

AccountType = Literal[
    "girokonto", "tagesgeld", "festgeld", "kreditkarte", "darlehen", "bausparen", "bargeld", "sonstiges"
]
AccountColor = Literal["blau", "tuerkis", "gruen", "gelb", "orange", "rot", "violett", "grau"]
Level = Literal["view", "edit", "manage"]


def _exact(v: object) -> object:
    """Beträge nur als Text oder ganze Zahl: Gleitkommazahlen sind ungenau (B-K-06)."""
    if isinstance(v, float):
        raise ValueError("Betrag als Text angeben, z. B. „1234.56“")
    return v


Money = Annotated[Decimal, BeforeValidator(_exact), Field(max_digits=14, decimal_places=2, allow_inf_nan=False)]


class AccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=100)
    type: AccountType
    bank_name: str | None = Field(default=None, max_length=100)
    holder: str | None = Field(default=None, max_length=100)
    iban: str | None = Field(default=None, max_length=50)
    card_last4: str | None = None
    opening_balance: Money
    opening_date: date
    group_name: str | None = Field(default=None, max_length=60)
    color: AccountColor = "blau"
    include_in_total: bool = True

    @field_validator("name", "bank_name", "holder", "group_name", mode="before")
    @classmethod
    def _clean(cls, v: object) -> object:
        return (" ".join(v.split()) or None) if isinstance(v, str) else v

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: object) -> object:
        if not v or (isinstance(v, str) and not v.strip()):
            raise ValueError("Bitte eine Bezeichnung angeben")
        return v

    @field_validator("iban")
    @classmethod
    def _iban(cls, v: str | None) -> str | None:
        v = iban_rules.normalize(v or "")
        if not v:
            return None
        if not iban_rules.is_valid_iban(v):
            raise ValueError("Die IBAN ist ungültig (Länge oder Prüfziffer)")
        return v

    @field_validator("card_last4", mode="before")
    @classmethod
    def _card(cls, v: object) -> object:
        v = v.strip() if isinstance(v, str) else v
        if not v:
            return None
        # Die vollständige Kartennummer wird bewusst nicht angenommen (B-K-03).
        if not (isinstance(v, str) and len(v) == 4 and v.isascii() and v.isdigit()):
            raise ValueError("Bitte nur die letzten vier Ziffern der Karte angeben")
        return v

    @field_validator("opening_date")
    @classmethod
    def _date(cls, v: date) -> date:
        if v > berlin_today():
            raise ValueError("Das Datum darf nicht in der Zukunft liegen")
        if v.year < 1950:
            raise ValueError("Bitte ein Datum ab 1950 angeben")
        return v

    @model_validator(mode="after")
    def _card_only_for_cards(self) -> "AccountIn":
        if self.type != "kreditkarte":
            self.card_last4 = None
        return self


class AccountUpdate(AccountIn):
    version: int


class VersionIn(BaseModel):
    version: int


class AccountBank(BaseModel):
    """Bankabruf eines Kontos. Ohne Angaben zum Zugang: Die sieht nur, wem er gehört (B-F-10)."""

    # Wird das Konto über einen Bankzugang abgerufen? (B-K-01)
    online: bool
    last_success_at: datetime | None
    # Von der Bank gemeldeter Saldo (B-K-06)
    balance: Decimal | None
    balance_date: date | None
    reported_at: datetime | None
    # Saldo der Bank minus berechneter Saldo zum selben Tag; None: nicht vergleichbar
    difference: Decimal | None


class AccountOut(BaseModel):
    """Konto aus Sicht der anfragenden Person. Beträge werden als Text übertragen."""

    id: uuid.UUID
    name: str
    type: AccountType
    bank_name: str | None
    holder: str | None
    iban: str | None
    card_last4: str | None
    currency: str
    opening_balance: Decimal
    opening_date: date
    # Saldo mit Herkunft (B-UI-05): Anfangssaldo, daraus und den Buchungen berechnet oder von der Bank gemeldet
    balance: Decimal
    balance_date: date
    balance_source: Literal["opening", "computed", "bank"]
    # Anzahl der Buchungen, unter anderem für die Rückfrage vor dem Löschen (B-K-07)
    transactions: int
    bank: AccountBank
    # Konto der Simulationsbank, zählt nie zum Gesamtsaldo (B-F-15)
    simulated: bool
    group_name: str | None
    color: AccountColor
    include_in_total: bool
    archived_at: datetime | None
    level: Level
    version: int


class AccountList(BaseModel):
    accounts: list[AccountOut]
    # Summe der aktiven, sichtbaren Konten mit „zählt zum Gesamtsaldo“
    total: Decimal
    counted: int


class LevelIn(BaseModel):
    """Stufe der Freigabe; ``null`` entzieht sie."""

    model_config = ConfigDict(extra="forbid")
    level: Level | None


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str
    # Sieht über die Rolle alle Konten, auch künftige; eine Freigabe je Konto ist nicht nötig
    all_accounts: bool
    # Höchste Stufe, die die Rolle zulässt; None: Freigaben wirken derzeit nicht
    max_level: Level | None
    active: bool
    is_self: bool


class GrantCell(BaseModel):
    account_id: uuid.UUID
    user_id: uuid.UUID
    level: Level


class SharedAccount(BaseModel):
    id: uuid.UUID
    name: str
    group_name: str | None
    archived: bool


class HouseholdAccess(BaseModel):
    persons: list[PersonOut]
    accounts: list[SharedAccount]
    grants: list[GrantCell]
