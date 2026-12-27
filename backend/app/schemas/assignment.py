"""Kategorien, Regeln, Teilbeträge und Umbuchungen (B-U, B-C)."""

import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain import iban as iban_rules
from app.domain.bank_statements import creditor_or_none
from app.models.assignment import CATEGORY_ICONS
from app.schemas.accounts import AccountColor, Money
from app.schemas.transactions import TransactionOut

Positive = Annotated[Money, Field(ge=0)]


def _squeeze(v: object) -> object:
    return (" ".join(v.split()) or None) if isinstance(v, str) else v


class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parent_id: uuid.UUID | None = None
    name: str = Field(max_length=60)
    direction: Literal["in", "out", "both"]
    color: AccountColor
    icon: str

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: object) -> object:
        v = _squeeze(v)
        if not v:
            raise ValueError("Bitte eine Bezeichnung angeben")
        return v

    @field_validator("icon")
    @classmethod
    def _icon(cls, v: str) -> str:
        if v not in CATEGORY_ICONS:
            raise ValueError("Unbekanntes Symbol")
        return v


class CategoryUpdate(CategoryIn):
    version: int


class CategoryOut(CategoryIn):
    model_config = ConfigDict(extra="ignore")
    id: uuid.UUID
    is_active: bool
    version: int
    # Buchungen auf Konten, die die anfragende Person sieht
    transactions: int


class CategoryList(BaseModel):
    categories: list[CategoryOut]
    # Sieht die Person alle Konten? Sonst können weitere Buchungen betroffen sein
    complete: bool


class ActiveIn(BaseModel):
    version: int
    active: bool


class MergeIn(BaseModel):
    version: int
    target_id: uuid.UUID


class RuleIn(BaseModel):
    """Alle angegebenen Bedingungen müssen zutreffen; Texte dürfen Alternativen mit Semikolon nennen."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=100)
    is_active: bool = True
    counterparty: str | None = Field(default=None, max_length=300)
    iban: str | None = Field(default=None, max_length=50)
    creditor_id: str | None = Field(default=None, max_length=50)
    text: str | None = Field(default=None, max_length=300)
    amount_min: Positive | None = None
    amount_max: Positive | None = None
    account_id: uuid.UUID | None = None
    direction: Literal["in", "out"] | None = None
    category_id: uuid.UUID | None = None
    display_name: str | None = Field(default=None, max_length=140)
    transfer_account_id: uuid.UUID | None = None
    transfer_create: bool = False

    _clean = field_validator("counterparty", "text", "display_name", mode="before")(_squeeze)

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: object) -> object:
        v = _squeeze(v)
        if not v:
            raise ValueError("Bitte eine Bezeichnung angeben")
        return v

    @field_validator("counterparty", "text")
    @classmethod
    def _not_empty(cls, v: str | None) -> str | None:
        return v if v and v.strip("; ") else None

    @field_validator("iban")
    @classmethod
    def _iban(cls, v: str | None) -> str | None:
        v = iban_rules.normalize(v or "")
        if v and not iban_rules.is_valid_iban(v):
            raise ValueError("Die IBAN ist ungültig (Länge oder Prüfziffer)")
        return v or None

    @field_validator("creditor_id")
    @classmethod
    def _creditor(cls, v: str | None) -> str | None:
        if not (v or "").strip():
            return None
        if not (value := creditor_or_none(v)):
            raise ValueError("Bitte im Format DE98ZZZ09999999999 angeben")
        return value

    @model_validator(mode="after")
    def _complete(self) -> "RuleIn":
        conditions = (self.counterparty, self.iban, self.creditor_id, self.text, self.amount_min, self.amount_max,
                      self.account_id)  # fmt: skip
        if all(c is None for c in conditions):
            raise ValueError("Bitte mindestens eine Bedingung angeben")
        if self.amount_min is not None and self.amount_max is not None and self.amount_min > self.amount_max:
            raise ValueError("Der Betrag „von“ darf nicht größer sein als „bis“")
        if self.category_id is None and self.display_name is None and self.transfer_account_id is None:
            raise ValueError("Bitte angeben, was die Regel bewirken soll")
        if self.transfer_account_id is None:
            self.transfer_create = False
        elif self.transfer_account_id == self.account_id:
            raise ValueError("Eine Umbuchung braucht zwei verschiedene Konten")
        return self


class RuleUpdate(RuleIn):
    version: int


class RuleTest(BaseModel):
    rule: RuleIn
    # Bei einer Änderung: die bisherige Regel, deren Platz in der Reihenfolge gilt
    rule_id: uuid.UUID | None = None


class RuleMove(BaseModel):
    version: int
    up: bool


class RuleOut(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    counterparty: str | None
    iban: str | None
    creditor_id: str | None
    text: str | None
    amount_min: Decimal | None
    amount_max: Decimal | None
    account_id: uuid.UUID | None
    direction: Literal["in", "out"] | None
    category_id: uuid.UUID | None
    display_name: str | None
    transfer_account_id: uuid.UUID | None
    transfer_create: bool
    owner: str | None
    own: bool
    editable: bool
    version: int


class RulePreview(BaseModel):
    matching: int
    # Diese Buchungen würde die Regel ändern
    changing: int
    # Hier entscheidet eine frühere Regel
    earlier: int
    # Von Hand zugeordnet oder aufgeteilt, bleibt unverändert (B-C-06)
    manual: int
    samples: list[TransactionOut]


class RuleApplied(BaseModel):
    changed: int


class PairIn(BaseModel):
    part_id: uuid.UUID
    other_part_id: uuid.UUID


class SideOut(BaseModel):
    part_id: uuid.UUID
    part_amount: Decimal
    transaction: TransactionOut


class ProposalOut(BaseModel):
    out: SideOut
    into: SideOut
    reason: str


class WaitingOut(BaseModel):
    transfer_id: uuid.UUID
    side: SideOut
    # Konto, auf dem die Gegenbuchung fehlt
    account_id: uuid.UUID
    # Darf die Person die Gegenbuchung dort anlegen?
    can_create: bool


class TransferOverview(BaseModel):
    proposals: list[ProposalOut]
    waiting: list[WaitingOut]


class Tasks(BaseModel):
    """Offene Zuordnungen für die Startseite (B-UI-03)."""

    unassigned: int
    proposals: int
    waiting: int
    # Fällige wiederkehrende Buchungen (B-I-33) und eingelesene Dateien, die auf Prüfung warten (B-I-06)
    templates: int
    imports: int
