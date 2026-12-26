"""Konten und Kontenfreigaben. Die Prüfung je Konto erfolgt in app.authz.accounts (B-R-06)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.db.session import get_db
from app.schemas.accounts import AccountIn, AccountList, AccountOut, AccountUpdate, HouseholdAccess, LevelIn, VersionIn
from app.schemas.common import Message
from app.services import accounts as svc

router = APIRouter(tags=["Konten"])
_read = require_object_permission("accounts.read")
_create = require_object_permission("accounts.create")
_share = require_object_permission("accounts.share")


@router.get("/accounts", response_model=AccountList)
def list_accounts(principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> AccountList:
    return svc.list_accounts(db, principal)


@router.post("/accounts", response_model=AccountOut, status_code=201)
def create_account(
    body: AccountIn, principal: Principal = Depends(_create), db: Session = Depends(get_db)
) -> AccountOut:
    return svc.create_account(db, principal, body)


@router.get("/accounts/{account_id}", response_model=AccountOut)
def get_account(
    account_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountOut:
    return svc.get_account(db, principal, account_id)


@router.put("/accounts/{account_id}", response_model=AccountOut)
def update_account(
    account_id: uuid.UUID, body: AccountUpdate, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountOut:
    data = AccountIn.model_validate(body.model_dump(exclude={"version"}))
    return svc.update_account(db, principal, account_id, body.version, data)


@router.post("/accounts/{account_id}/archive", response_model=AccountOut)
def archive_account(
    account_id: uuid.UUID, body: VersionIn, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountOut:
    return svc.set_archived(db, principal, account_id, body.version, True)


@router.post("/accounts/{account_id}/restore", response_model=AccountOut)
def restore_account(
    account_id: uuid.UUID, body: VersionIn, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AccountOut:
    return svc.set_archived(db, principal, account_id, body.version, False)


@router.delete("/accounts/{account_id}", response_model=Message)
def delete_account(
    account_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Message:
    svc.delete_account(db, principal, account_id, version)
    return Message(message="Das Konto wurde endgültig gelöscht.")


@router.get("/household/access", response_model=HouseholdAccess)
def household_access(principal: Principal = Depends(_share), db: Session = Depends(get_db)) -> HouseholdAccess:
    return svc.household_access(db, principal)


@router.put("/accounts/{account_id}/access/{user_id}", response_model=Message)
def set_access(
    account_id: uuid.UUID,
    user_id: uuid.UUID,
    body: LevelIn,
    principal: Principal = Depends(_share),
    db: Session = Depends(get_db),
) -> Message:
    svc.set_access(db, principal, account_id, user_id, body.level)
    return Message(message="Die Freigabe wurde gespeichert.")


@router.get("/household/persons/{user_id}/accounts", response_model=AccountList)
def view_as(user_id: uuid.UUID, principal: Principal = Depends(_share), db: Session = Depends(get_db)) -> AccountList:
    return svc.view_as(db, principal, user_id)
