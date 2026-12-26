"""Bankzugänge und Bankabruf. Zugänge gehören immer der angemeldeten Person (B-F-10)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.db.session import get_db
from app.schemas.banking import (
    AccountDecision,
    AnswerIn,
    BankOut,
    ConnectionIn,
    ConnectionOut,
    ConnectionUpdate,
    RunOut,
    SyncIn,
)
from app.services import bank_connections as svc
from app.services import bank_sync

router = APIRouter(prefix="/bank", tags=["Bankabruf"])
_manage = require_object_permission("connections.manage")


@router.get("/banks", response_model=list[BankOut])
def banks(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[BankOut]:
    return svc.selectable_banks(db)


@router.get("/connections", response_model=list[ConnectionOut])
def connections(principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[ConnectionOut]:
    return svc.list_connections(db, principal)


@router.post("/connections", response_model=ConnectionOut, status_code=201)
def create_connection(
    body: ConnectionIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ConnectionOut:
    return svc.get(db, principal, svc.create(db, principal, body))


@router.put("/connections/{connection_id}", response_model=ConnectionOut)
def update_connection(
    connection_id: uuid.UUID,
    body: ConnectionUpdate,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ConnectionOut:
    svc.update(db, principal, connection_id, body)
    return svc.get(db, principal, connection_id)


@router.delete("/connections/{connection_id}", status_code=204)
def delete_connection(
    connection_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> None:
    svc.delete(db, principal, connection_id, version)


@router.delete("/connections/{connection_id}/pin", response_model=ConnectionOut)
def forget_pin(
    connection_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ConnectionOut:
    svc.forget_pin(db, principal, connection_id)
    return svc.get(db, principal, connection_id)


@router.post("/connections/{connection_id}/accounts/{ca_id}", response_model=ConnectionOut)
def decide_account(
    connection_id: uuid.UUID,
    ca_id: uuid.UUID,
    body: AccountDecision,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ConnectionOut:
    svc.decide(db, principal, connection_id, ca_id, body)
    return svc.get(db, principal, connection_id)


@router.post("/connections/{connection_id}/sync", response_model=RunOut, status_code=202)
def sync(
    connection_id: uuid.UUID, body: SyncIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> RunOut:
    return bank_sync.get_run(db, principal, bank_sync.start(db, principal, connection_id, body.account_id))


@router.post("/sync", response_model=list[RunOut], status_code=202)
def sync_all(principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[RunOut]:
    return [bank_sync.get_run(db, principal, i) for i in bank_sync.start_all(db, principal)]


@router.get("/runs", response_model=list[RunOut])
def runs(
    connection_id: uuid.UUID | None = None, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> list[RunOut]:
    return bank_sync.list_runs(db, principal, connection_id)


@router.get("/runs/{run_id}", response_model=RunOut)
def run(run_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> RunOut:
    return bank_sync.get_run(db, principal, run_id)


@router.post("/runs/{run_id}/answer", status_code=204)
def answer(
    run_id: uuid.UUID, body: AnswerIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> None:
    bank_sync.answer(db, principal, run_id, body.prompt_id, body.value.get_secret_value(), body.save)


@router.post("/runs/{run_id}/cancel", status_code=204)
def cancel(run_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> None:
    bank_sync.cancel(db, principal, run_id)
