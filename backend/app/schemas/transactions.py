import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.time import berlin_today
from app.domain import statement_tables as tables
from app.schemas.accounts import Level, Money

Decision = Literal["import", "merge", "skip"]


def _squeeze(v: object) -> object:
    return (" ".join(v.split()) or None) if isinstance(v, str) else v


def _not_zero(v: Decimal) -> Decimal:
    if v == 0:
        raise ValueError("Bitte einen Betrag ungleich 0 angeben")
    return v


def _tag(v: str) -> str:
    v = " ".join(v.split()).lstrip("#").strip()
    if not v or len(v) > 40:
        raise ValueError("Schlagwörter haben 1 bis 40 Zeichen")
    if "," in v or ";" in v:
        raise ValueError("Schlagwörter enthalten weder Komma noch Semikolon")
    return v


def _unique(v: list[str]) -> list[str]:
    """Groß- und Kleinschreibung unterscheidet Schlagwörter nicht."""
    seen: dict[str, str] = {}
    for t in v:
        seen.setdefault(t.casefold(), t)
    return list(seen.values())


Tag = Annotated[str, AfterValidator(_tag)]
#: Schlagwörter einer Buchung (B-C-09)
Tags = Annotated[list[Tag], Field(max_length=10), AfterValidator(_unique)]


class OwnData(BaseModel):
    """Eigene Angaben, bei jeder Buchung änderbar (B-I-32)."""

    model_config = ConfigDict(extra="forbid")
    tags: Tags = Field(default_factory=list)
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
    tags: Tags = Field(default_factory=list)
    _clean_text = field_validator("counterparty_name", "purpose", "note", mode="before")(_squeeze)

    @field_validator("booking_date")
    @classmethod
    def _date(cls, v: date) -> date:
        if v > berlin_today():
            raise ValueError("Das Datum darf nicht in der Zukunft liegen")
        return v

    _amount = field_validator("amount")(_not_zero)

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

    _amount = field_validator("amount")(_not_zero)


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


class TagIn(BaseModel):
    """Schlagwörter für mehrere markierte Buchungen."""

    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    add: Tags = Field(default_factory=list)
    remove: Tags = Field(default_factory=list)

    @model_validator(mode="after")
    def _any(self) -> "TagIn":
        if not (self.add or self.remove):
            raise ValueError("Bitte ein Schlagwort angeben")
        return self


class TagOut(BaseModel):
    name: str
    count: int


class TagRename(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Tag
    # Leer: das Schlagwort überall entfernen
    new_name: Tag | None


class Changed(BaseModel):
    changed: int


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    file_name: str
    mime: str
    file_size: int


class CashCountIn(BaseModel):
    """Kassensturz: gezählter Betrag eines Bargeldkontos (B-I-34)."""

    model_config = ConfigDict(extra="forbid")
    counted: Money = Field(ge=0)
    # Kontostand, den die Person beim Zählen gesehen hat
    expected: Money
    category_id: uuid.UUID | None = None


class CandidateOut(BaseModel):
    """Offener Teilbetrag auf einem anderen Konto, der zu einer Sammelbuchung gehören kann (B-U-09)."""

    part_id: uuid.UUID
    transaction_id: uuid.UUID
    account_id: uuid.UUID
    booking_date: date
    name: str | None
    purpose: str | None
    amount: Decimal


class CollectIn(BaseModel):
    """Gegenbuchungen einer Sammelbuchung. Eine Differenz wird ein eigener Teilbetrag."""

    model_config = ConfigDict(extra="forbid")
    version: int
    part_ids: list[uuid.UUID] = Field(min_length=1, max_length=49)
    rest_category_id: uuid.UUID | None = None
    rest_note: str | None = Field(default=None, max_length=500)
    _clean_note = field_validator("rest_note", mode="before")(_squeeze)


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
    tags: list[str]
    receipts: list[ReceiptOut]
    # Differenz aus einem Kassensturz (B-I-34)
    adjustment: bool
    # In der Importvorschau berichtigt: Feld → gelesener Wert (B-I-22)
    corrected: dict[str, Any] | None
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


class CorrectionIn(BaseModel):
    """Berichtigte Angaben eines gelesenen Umsatzes (B-I-22)."""

    model_config = ConfigDict(extra="forbid")
    version: int
    booking_date: date
    amount: Money
    counterparty_name: str | None = Field(default=None, max_length=140)
    purpose: str | None = Field(default=None, max_length=500)
    _clean_text = field_validator("counterparty_name", "purpose", mode="before")(_squeeze)
    _amount = field_validator("amount")(_not_zero)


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
    # Berichtigt: Feld → in der Datei gelesener Wert; None: unverändert
    original: dict[str, Any] | None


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


# ------------------------------------------------------------------------------------------------- Vorlagen, Ordner

TemplateInterval = Literal["weekly", "biweekly", "monthly", "quarterly", "halfyearly", "yearly"]


class TemplateIn(BaseModel):
    """Vorlage einer wiederkehrenden Buchung (B-I-33)."""

    model_config = ConfigDict(extra="forbid")
    account_id: uuid.UUID
    amount: Money
    counterparty_name: str | None = Field(default=None, max_length=140)
    purpose: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)
    tags: Tags = Field(default_factory=list)
    category_id: uuid.UUID | None = None
    # Umbuchung: Die Gegenbuchung auf diesem Konto entsteht mit
    counter_account_id: uuid.UUID | None = None
    interval: TemplateInterval
    next_date: date
    end_date: date | None = None
    automatic: bool = False
    is_active: bool = True
    _clean_text = field_validator("counterparty_name", "purpose", "note", mode="before")(_squeeze)
    _amount = field_validator("amount")(_not_zero)

    @model_validator(mode="after")
    def _complete(self) -> "TemplateIn":
        if not self.counterparty_name and not self.purpose:
            raise ValueError("Bitte angeben, an wen, von wem oder wofür")
        if self.end_date and self.end_date < self.next_date:
            raise ValueError("Das Ende liegt vor dem nächsten Termin")
        if self.counter_account_id == self.account_id:
            raise ValueError("Eine Umbuchung braucht zwei verschiedene Konten")
        return self


class TemplateUpdate(TemplateIn):
    version: int


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    account_id: uuid.UUID
    amount: Decimal
    counterparty_name: str | None
    purpose: str | None
    note: str | None
    tags: list[str]
    category_id: uuid.UUID | None
    counter_account_id: uuid.UUID | None
    interval: TemplateInterval
    # Leer: alle Termine sind gebucht
    next_date: date | None
    end_date: date | None
    automatic: bool
    is_active: bool
    version: int
    due: bool = False
    # Darf die Person beide Konten bearbeiten?
    editable: bool = False


class TemplateBookIn(BaseModel):
    """Fälligen Termin buchen, auf Wunsch mit anderem Betrag oder Tag."""

    model_config = ConfigDict(extra="forbid")
    version: int
    amount: Money | None = None
    booking_date: date | None = None


class InboxIn(BaseModel):
    """Überwachter Ordner eines Kontos (B-I-06)."""

    model_config = ConfigDict(extra="forbid")
    folder: str = Field(max_length=60)
    automatic: bool = False

    @field_validator("folder", mode="before")
    @classmethod
    def _folder(cls, v: object) -> object:
        if isinstance(v, str):
            v = v.strip().lower()
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", v):
                raise ValueError("Erlaubt sind Buchstaben ohne Umlaute, Ziffern, Bindestrich und Unterstrich")
        return v


class InboxOut(BaseModel):
    # Kann der Server den Importordner lesen und beschreiben?
    available: bool
    folder: str | None
    automatic: bool
    last_file_at: datetime | None
    last_error: str | None
    # Eingelesen wird mit den Rechten der Person, die den Ordner eingerichtet hat
    set_by: str | None
