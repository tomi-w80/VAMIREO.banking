"""Sys → Banking: Bankenliste, FinTS-Produktnummer, Simulation (B-F-01, B-F-13, B-F-15).

Die Produktnummer wird nie vollständig ausgegeben. Zugänge und Konten sind hier nicht sichtbar (TA-A04).
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.authn.deps import require_any_system, require_system
from app.authz.principal import Principal
from app.db.session import get_db
from app.schemas.banking import BankAdminOut, BankIn, BankingSettingsIn, BankingSettingsOut, BankUpdate
from app.services import bank_settings as svc

router = APIRouter(prefix="/admin/banking", tags=["Administration: Banking"])
_manage = require_system("system.banking.manage")
_view = require_any_system("system.banking.read", "system.banking.manage")


@router.get("/settings", response_model=BankingSettingsOut)
def get_settings(_: Principal = Depends(_view), db: Session = Depends(get_db)) -> BankingSettingsOut:
    return svc.get(db)


@router.put("/settings", response_model=BankingSettingsOut)
def put_settings(
    body: BankingSettingsIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> BankingSettingsOut:
    return svc.save(db, principal, body)


@router.get("/banks", response_model=list[BankAdminOut])
def banks(_: Principal = Depends(_view), db: Session = Depends(get_db)) -> list[BankAdminOut]:
    return svc.list_banks(db)


@router.post("/banks", response_model=list[BankAdminOut], status_code=201)
def create_bank(
    body: BankIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> list[BankAdminOut]:
    svc.create_bank(db, principal, body)
    return svc.list_banks(db)


@router.put("/banks/{bank_id}", response_model=list[BankAdminOut])
def update_bank(
    bank_id: uuid.UUID, body: BankUpdate, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> list[BankAdminOut]:
    svc.update_bank(db, principal, bank_id, body)
    return svc.list_banks(db)


@router.delete("/banks/{bank_id}", response_model=list[BankAdminOut])
def delete_bank(
    bank_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> list[BankAdminOut]:
    svc.delete_bank(db, principal, bank_id, version)
    return svc.list_banks(db)
