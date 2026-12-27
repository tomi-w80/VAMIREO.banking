"""Auswertungen, Export, Budgets und Prognose. Es zählen nur Konten, die die Person sieht (B-A-05, B-R-06)."""

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.download import attachment
from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.db.session import get_db
from app.schemas.reports import (
    AccountAlertIn,
    AccountAlertOut,
    BudgetIn,
    BudgetList,
    Cashflow,
    CategoryReport,
    Forecast,
    HideIn,
    Wealth,
)
from app.services import alerts, budgets, categories, exports, forecast, pdf, reports

router = APIRouter(tags=["Auswertungen"])
_read = require_object_permission("accounts.read")
_budgets = require_object_permission("budgets.manage")

Accounts = Query(default=[], max_length=100, description="Mehrfach möglich; ohne: alle, die zum Gesamtsaldo zählen")
Format = Literal["csv", "pdf"]


def _file(db: Session, doc: exports.Document, kind: Format) -> Response:
    name = "".join(c if c.isalnum() else "-" for c in f"{doc.title} {doc.period}").replace("--", "-").strip("-")
    if kind == "csv":
        return attachment(exports.to_csv(doc), f"{name}.csv", "text/csv; charset=utf-8")
    return attachment(pdf.render(db, doc), f"{name}.pdf", "application/pdf")


@router.get("/reports/cashflow", response_model=Cashflow)
def cashflow(
    date_from: date,
    date_to: date,
    account_id: list[uuid.UUID] = Accounts,
    unit: Literal["month", "year"] | None = None,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Cashflow:
    return reports.cashflow(db, principal, account_id, date_from, date_to, unit)


@router.get("/reports/categories", response_model=CategoryReport)
def by_category(
    date_from: date,
    date_to: date,
    direction: Literal["in", "out"] = "out",
    account_id: list[uuid.UUID] = Accounts,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> CategoryReport:
    return reports.by_category(db, principal, account_id, date_from, date_to, direction)


@router.get("/reports/wealth", response_model=Wealth)
def wealth(
    date_from: date,
    date_to: date,
    account_id: list[uuid.UUID] = Accounts,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Wealth:
    return reports.wealth(db, principal, account_id, date_from, date_to)


@router.get("/reports/{report}/export")
def export(
    report: Literal["cashflow", "categories", "wealth"],
    date_from: date,
    date_to: date,
    format: Format,
    direction: Literal["in", "out"] = "out",
    unit: Literal["month", "year"] | None = None,
    account_id: list[uuid.UUID] = Accounts,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Response:
    if report == "cashflow":
        doc = exports.cashflow(reports.cashflow(db, principal, account_id, date_from, date_to, unit))
    elif report == "categories":
        doc = exports.by_category(reports.by_category(db, principal, account_id, date_from, date_to, direction))
    else:
        doc = exports.wealth(reports.wealth(db, principal, account_id, date_from, date_to))
    return _file(db, doc, format)


@router.get("/forecast", response_model=Forecast)
def get_forecast(
    weeks: int = Query(default=8, ge=1, le=26),
    account_id: list[uuid.UUID] = Accounts,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Forecast:
    return forecast.forecast(db, principal, account_id, weeks)


@router.put("/forecast/hidden", status_code=204)
def hide(body: HideIn, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> None:
    forecast.hide(db, principal, body.key, body.hidden)


@router.get("/budgets", response_model=BudgetList)
def get_budgets(month: date, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> BudgetList:
    return budgets.budgets(db, principal, month)


@router.put("/budgets", response_model=BudgetList)
def set_budget(body: BudgetIn, principal: Principal = Depends(_budgets), db: Session = Depends(get_db)) -> BudgetList:
    budgets.save(db, principal, body)
    return budgets.budgets(db, principal, body.month)


@router.get("/budgets/export")
def export_budgets(
    month: date, format: Format, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> Response:
    names = categories.full_names(db)
    return _file(db, exports.budgets(budgets.budgets(db, principal, month), names), format)


@router.get("/accounts/{account_id}/alert", response_model=AccountAlertOut)
def get_alert(
    account_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountAlertOut:
    return alerts.get_alert(db, principal, account_id)


@router.put("/accounts/{account_id}/alert", response_model=AccountAlertOut)
def set_alert(
    account_id: uuid.UUID, body: AccountAlertIn, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountAlertOut:
    return alerts.set_alert(db, principal, account_id, body)
