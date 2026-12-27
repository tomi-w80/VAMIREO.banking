"""Auswertungen, Budgets und Prognose (B-A-01 bis B-A-07)."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.accounts import Money

Interval = Literal["weekly", "monthly", "quarterly", "halfyearly", "yearly"]


class ReportAccount(BaseModel):
    id: uuid.UUID
    name: str
    color: str
    archived: bool
    simulated: bool


class Report(BaseModel):
    """Jede Auswertung nennt ihre Konten und ihren Zeitraum (B-A-04)."""

    accounts: list[ReportAccount]
    date_from: date
    date_to: date


class Flow(BaseModel):
    """Einnahmen (≥ 0) und Ausgaben (≤ 0) eines Zeitraums."""

    date_from: date
    date_to: date
    income: Decimal
    expense: Decimal
    balance: Decimal


class Comparison(BaseModel):
    """Vorzeitraum und der damit verglichene Teil des gewählten Zeitraums."""

    current: Flow
    previous: Flow
    # Konten, deren Daten erst im oder nach dem Vorzeitraum beginnen
    incomplete: list[uuid.UUID]


class Cashflow(Report):
    unit: Literal["month", "year"]
    total: Flow
    periods: list[Flow]
    comparison: Comparison
    unassigned: int


class CategorySum(BaseModel):
    """Summe einer Kategorie in einer Richtung; ``opposite``: Beträge der Gegenrichtung, etwa Erstattungen."""

    # Kategorie, „none“ (nicht zugeordnet) oder „transfer“ (Umbuchung mit nicht einbezogenem Konto, ohne Kategorie)
    key: str
    name: str
    amount: Decimal
    opposite: Decimal
    previous: Decimal
    transactions: int
    # Nur bei Hauptkategorien: Unterkategorien und der Rest ohne Unterkategorie (``exact``)
    children: list["CategorySum"] = []
    exact: bool = False


class CategoryReport(Report):
    direction: Literal["in", "out"]
    total: Decimal
    previous_total: Decimal
    compare_from: date
    compare_to: date
    rows: list[CategorySum]


class WealthPoint(BaseModel):
    day: date
    total: Decimal | None
    # Konten ohne gesicherte Daten an diesem Tag (B-A-03)
    uncertain: list[uuid.UUID]


class WealthSeries(BaseModel):
    account_id: uuid.UUID
    # Kontostand je Tag aus ``points``; leer vor Beginn der Daten
    values: list[Decimal | None]


class Wealth(Report):
    unit: Literal["day", "month"]
    points: list[WealthPoint]
    series: list[WealthSeries]


class BudgetOut(BaseModel):
    category_id: uuid.UUID
    amount: Decimal
    # Ausgaben abzüglich Erstattungen, nie negativ
    spent: Decimal
    remaining: Decimal
    exceeded: bool
    since: date


class BudgetList(BaseModel):
    month: date
    # Budgets des Haushalts oder eigene der Person
    household: bool
    can_edit: bool
    accounts: list[ReportAccount]
    items: list[BudgetOut]
    # Ohne Unterkategorien, deren Hauptkategorie selbst ein Budget hat
    total: Decimal
    total_spent: Decimal


class BudgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category_id: uuid.UUID
    # Gilt ab diesem Monat bis zur nächsten Änderung
    month: date
    amount: Money | None
    # Betrag, den die Ansicht zuletzt gezeigt hat: Fremde Änderungen werden nicht unbemerkt überschrieben
    expected: Money | None = None

    @field_validator("amount")
    @classmethod
    def _amount(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v <= 0:
            raise ValueError("Bitte einen Betrag über 0 angeben")
        return v

    @field_validator("month")
    @classmethod
    def _month(cls, v: date) -> date:
        if not 2000 <= v.year <= 2100:
            raise ValueError("Bitte einen Monat angeben")
        return v.replace(day=1)


class Recurring(BaseModel):
    key: str
    account_id: uuid.UUID
    name: str
    category_id: uuid.UUID | None
    interval: Interval
    amount: Decimal
    last_date: date
    next_date: date
    count: int
    # Umbuchung zwischen einbezogenen Konten: ändert den Gesamtsaldo nicht
    neutral: bool
    hidden: bool


class ForecastEvent(BaseModel):
    day: date
    key: str
    name: str
    account_id: uuid.UUID
    amount: Decimal
    neutral: bool


class ForecastPoint(BaseModel):
    day: date
    total: Decimal


class ForecastAccount(BaseModel):
    account_id: uuid.UUID
    balance: Decimal
    end: Decimal
    lowest: Decimal
    lowest_day: date


class Forecast(Report):
    weeks: int
    start: Decimal
    end: Decimal
    lowest: ForecastPoint
    points: list[ForecastPoint]
    events: list[ForecastEvent]
    by_account: list[ForecastAccount]
    recurring: list[Recurring]


class HideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[0-9a-f]{64}$")
    hidden: bool


class AccountAlertIn(BaseModel):
    """Eigene Hinweise zu einem Konto; beide leer: keine."""

    model_config = ConfigDict(extra="forbid")
    balance_below: Money | None = None
    statement_days: int | None = Field(default=None, ge=1, le=400)


class AccountAlertOut(BaseModel):
    balance_below: Decimal | None
    statement_days: int | None
