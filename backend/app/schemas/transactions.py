import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.time import berlin_today
from app.domain import statement_tables as tables
from app.schemas.accounts import Level, Money

Decision = Literal["import", "merge", "skip"]


def _squeeze(v: object) -> object:
    return (" ".join(v.split()) or None) if isinstance(v, str) else v


class OwnData(BaseModel):
    """Eigene Angaben, bei jeder Buchung änderbar (B-I-32)."""

    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, max_length=140)
    note: str | None = Field(default=None, max_length=500)
    _clean_own = field_validator("display_name", "note", mode="before")(_squeeze)


class TransactionIn(BaseModel):
    """Manuelle Buchung (B-I-30). Das Vorzeichen des Betrags unterscheidet Einnahme und Ausgabe."""

    model_config = ConfigDict(extra="forbid")
    booking_date: date
    amount: Money
    counterparty_name: str | None = Field(default=None, max_length=140)
    purpose: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)
    _clean_text = field_validator("counterparty_name", "purpose", "note", mode="before")(_squeeze)

    @field_validator("booking_date")
    @classmethod
    def _date(cls, v: date) -> date:
        if v > berlin_today():
            raise ValueError("Das Datum darf nicht in der Zukunft liegen")
        return v

    @field_validator("amount")
    @classmethod
    def _amount(cls, v: Decimal) -> Decimal:
        if v == 0:
            raise ValueError("Bitte einen Betrag ungleich 0 angeben")
        return v

    @model_validator(mode="after")
    def _described(self) -> "TransactionIn":
        if not self.counterparty_name and not self.purpose:
            raise ValueError("Bitte angeben, an wen, von wem oder wofür")
        return self


class TransferIn(BaseModel):
    """Teilbetrag als Umbuchung mit einem eigenen Konto führen (B-U-02 bis B-U-04)."""

    model_config = ConfigDict(extra="forbid")
    account_id: uuid.UUID
    # Gegenbuchung anlegen, falls noch keine vorhanden ist
    create: bool = False


class TransactionCreate(TransactionIn):
    account_id: uuid.UUID
    category_id: uuid.UUID | None = None
    transfer: TransferIn | None = None


class PartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Vorhandener Teilbetrag; fehlt bei einem neuen
    id: uuid.UUID | None = None
    amount: Money
    category_id: uuid.UUID | None = None
    note: str | None = Field(default=None, max_length=500)
    transfer: TransferIn | None = None
    _clean_note = field_validator("note", mode="before")(_squeeze)

    @field_validator("amount")
    @classmethod
    def _amount(cls, v: Decimal) -> Decimal:
        if v == 0:
            raise ValueError("Bitte einen Betrag ungleich 0 angeben")
        return v


class PartsUpdate(BaseModel):
    """Vollständige Aufteilung einer Buchung; ein einziger Teilbetrag bedeutet: nicht aufgeteilt (B-C-04)."""

    model_config = ConfigDict(extra="forbid")
    version: int
    parts: list[PartIn] = Field(min_length=1, max_length=50)


class CategorizeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    category_id: uuid.UUID | None


class CategorizeOut(BaseModel):
    changed: int
    # Aufgeteilte Buchungen haben mehrere Kategorien und bleiben unverändert
    skipped: int


class TransactionUpdate(TransactionIn):
    version: int


class OwnDataUpdate(OwnData):
    version: int


class PartRule(BaseModel):
    # Name nur, wenn die Person die Regel sehen darf (B-C-08)
    id: uuid.UUID | None
    name: str | None


class PartTransfer(BaseModel):
    """Umbuchung, nur wenn beide Konten sichtbar sind (B-U-07)."""

    id: uuid.UUID
    # Das jeweils andere Konto
    account_id: uuid.UUID
    account_name: str
    status: Literal["linked", "expected"]
    source: Literal["auto", "manual", "rule"]
    counter_transaction_id: uuid.UUID | None
    # Die Gegenbuchung hat die Anwendung angelegt; sie verschwindet beim Aufheben
    counter_created: bool


class PartOut(BaseModel):
    id: uuid.UUID
    amount: Decimal
    category_id: uuid.UUID | None
    category_source: Literal["manual", "rule"] | None
    rule: PartRule | None
    note: str | None
    transfer: PartTransfer | None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    account_id: uuid.UUID
    source: Literal["manual", "import", "bank"]
    # Vorgemerkt: noch nicht gebucht, zählt nicht zum Saldo (B-F-12)
    pending: bool
    import_id: uuid.UUID | None
    booking_date: date
    value_date: date | None
    amount: Decimal
    counterparty_name: str | None
    counterparty_iban: str | None
    counterparty_bic: str | None
    purpose: str | None
    booking_text: str | None
    bank_reference: str | None
    end_to_end_id: str | None
    mandate_reference: str | None
    creditor_id: str | None
    original_amount: str | None
    card_last4: str | None
    display_name: str | None
    note: str | None
    manual_data: dict[str, Any] | None
    parts: list[PartOut]
    version: int


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    # Summen über alle gefundenen Buchungen, nicht nur über diese Seite. Umbuchungen zwischen den betrachteten Konten
    # zählen weder als Eingang noch als Ausgang (B-U-05)
    sum_in: Decimal
    sum_out: Decimal
    neutral: int


class Suggestion(BaseModel):
    counterparty_name: str
    purpose: str | None


class Mapping(BaseModel):
    """Spaltenzuordnung einer Tabelle (B-I-10)."""

    model_config = ConfigDict(extra="forbid")
    sheet: str | None = Field(default=None, max_length=100)
    delimiter: Literal[";", ",", "\t", "|"] | None = None
    header_row: int | None = Field(default=None, ge=1, le=1000)
    columns: dict[str, str] = Field(default_factory=dict, max_length=len(tables.FIELDS))
    date_format: Literal["auto", "%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y"] = "auto"
    decimal: Literal[",", "."] = ","
    invert: bool = False
    pending_values: list[str] = Field(default_factory=lambda: list(tables.DEFAULT_PENDING), max_length=20)
    debit_values: list[str] = Field(default_factory=lambda: ["S", "Soll"], max_length=20)

    @field_validator("columns")
    @classmethod
    def _known(cls, v: dict[str, str]) -> dict[str, str]:
        if set(v) - set(tables.FIELDS):
            raise ValueError("Unbekanntes Feld in der Zuordnung")
        return {k: c for k, c in v.items() if c}


class MappingIn(BaseModel):
    version: int
    mapping: Mapping


class DecisionIn(BaseModel):
    version: int
    decision: Decision


class ApplyIn(BaseModel):
    version: int
    # Ausdrückliche Bestätigung, wenn Zeilen fehlerhaft sind oder Salden abweichen (B-I-21)
    confirm: bool = False


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    booking_date: date
    counterparty_name: str | None
    purpose: str | None
    note: str | None


class ImportRowOut(BaseModel):
    id: uuid.UUID
    position: int
    booking_date: date | None
    value_date: date | None
    amount: Decimal | None
    counterparty_name: str | None
    purpose: str | None
    booking_text: str | None
    original_amount: str | None
    action: str
    messages: list[str]
    decision: Decision
    match: MatchOut | None


class BalanceCheck(BaseModel):
    """Kontostand nach dem Import gegen den Endsaldo der Datei (B-I-21, B-K-06)."""

    date: date
    file: Decimal
    computed: Decimal
    ok: bool
    # Endsaldo ist aus Kreditrahmen und Verfügungsrahmen berechnet
    derived: bool


class ImportOut(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    account_name: str
    level: Level
    format: str
    format_label: str
    status: Literal["preview", "applied", "filed"]
    file_name: str
    file_size: int
    created_at: datetime
    applied_at: datetime | None
    transactions: int
    version: int


class ImportDetail(ImportOut):
    period: list[date] | None
    errors: list[str]
    warnings: list[str]
    # Punkte, die vor der Übernahme ausdrücklich zu bestätigen sind
    problems: list[str]
    needs_mapping: bool
    headers: list[str]
    sheets: list[str]
    mapping: dict[str, Any] | None
    fields: dict[str, str]
    counts: dict[str, int]
    sum_in: Decimal
    sum_out: Decimal
    balance: BalanceCheck | None
    # Folgen einer Rücknahme: entfernte, wiederhergestellte und mit eigenen Angaben versehene Buchungen (B-I-05)
    revert: dict[str, int] | None
    rows: list[ImportRowOut]
