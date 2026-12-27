"""Buchungen und Dateiimport. Die Prüfung je Konto erfolgt in app.authz.accounts (B-R-06)."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.download import attachment
from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.core.errors import bad_request
from app.db.session import get_db
from app.domain.bank_statements import MAX_FILE_BYTES
from app.schemas.common import Message
from app.schemas.transactions import (
    ApplyIn,
    CategorizeIn,
    CategorizeOut,
    DecisionIn,
    ImportDetail,
    ImportOut,
    MappingIn,
    OwnData,
    OwnDataUpdate,
    PartsUpdate,
    Suggestion,
    TransactionCreate,
    TransactionIn,
    TransactionOut,
    TransactionPage,
    TransactionUpdate,
)
from app.services import exports, imports
from app.services import transactions as svc

router = APIRouter(tags=["Buchungen"])
_read = require_object_permission("accounts.read")
_write = require_object_permission("accounts.write")


def transaction_filter(
    account_id: list[uuid.UUID] = Query(default=[], max_length=100, description="Mehrfach möglich; ohne: alle"),
    q: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
    direction: Literal["in", "out"] | None = None,
    import_id: uuid.UUID | None = None,
    category: str | None = Query(
        default=None,
        max_length=36,
        description="Kennung, „none“ für nicht zugeordnet oder „transfer“ für Umbuchungen mit nicht gewählten Konten",
    ),
    exact: bool = Query(default=False, description="Nur diese Kategorie, ohne Unterkategorien"),
    transfer: Literal["yes", "no"] | None = None,
    pending: bool | None = None,
    amount_min: Decimal | None = Query(default=None, ge=0, max_digits=14, decimal_places=2),
    amount_max: Decimal | None = Query(default=None, ge=0, max_digits=14, decimal_places=2),
) -> svc.Filter:
    return svc.Filter(
        account_ids=account_id, q=q, date_from=date_from, date_to=date_to, direction=direction, import_id=import_id,
        category=category, exact=exact, transfer=transfer, pending=pending, amount_min=amount_min,
        amount_max=amount_max,
    )  # fmt: skip


@router.get("/transactions", response_model=TransactionPage)
def list_transactions(
    wanted: svc.Filter = Depends(transaction_filter),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> TransactionPage:
    return svc.list_transactions(db, principal, wanted, offset, limit)


@router.get("/transactions/export")
def export(
    wanted: svc.Filter = Depends(transaction_filter),
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> Response:
    """Gefundene Umsätze als CSV, je Teilbetrag eine Zeile (B-A-05)."""
    return attachment(exports.transactions_csv(db, principal, wanted), "Umsaetze.csv", "text/csv; charset=utf-8")


@router.get("/accounts/{account_id}/suggestions", response_model=list[Suggestion])
def suggestions(
    account_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> list[Suggestion]:
    return svc.suggestions(db, principal, account_id)


@router.post("/transactions", response_model=TransactionOut, status_code=201)
def create(
    body: TransactionCreate, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> TransactionOut:
    return svc.create(db, principal, body)


@router.put("/transactions/{transaction_id}", response_model=TransactionOut)
def update(
    transaction_id: uuid.UUID,
    body: TransactionUpdate,
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> TransactionOut:
    data = TransactionIn.model_validate(body.model_dump(exclude={"version"}))
    return svc.update_manual(db, principal, transaction_id, body.version, data)


@router.put("/transactions/{transaction_id}/own", response_model=TransactionOut)
def update_own(
    transaction_id: uuid.UUID,
    body: OwnDataUpdate,
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> TransactionOut:
    data = OwnData(display_name=body.display_name, note=body.note)
    return svc.update_own(db, principal, transaction_id, body.version, data)


@router.put("/transactions/{transaction_id}/parts", response_model=TransactionOut)
def set_parts(
    transaction_id: uuid.UUID, body: PartsUpdate, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> TransactionOut:
    return svc.set_parts(db, principal, transaction_id, body.version, body.parts)


@router.post("/transactions/categorize", response_model=CategorizeOut)
def categorize(
    body: CategorizeIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> CategorizeOut:
    return svc.categorize(db, principal, body.ids, body.category_id)


@router.get("/transactions/{transaction_id}", response_model=TransactionOut)
def get_transaction(
    transaction_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> TransactionOut:
    return svc.one_out(db, principal, svc.get_transaction(db, principal, transaction_id)[0])


@router.delete("/transactions/{transaction_id}", response_model=Message)
def delete(
    transaction_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> Message:
    svc.delete(db, principal, transaction_id, version)
    return Message(message="Die Buchung wurde gelöscht.")


# ------------------------------------------------------------------------------------------------- Import


@router.get("/imports", response_model=list[ImportOut])
def list_imports(
    account_id: uuid.UUID | None = None, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> list[ImportOut]:
    return imports.list_imports(db, principal, account_id)


@router.post("/imports", response_model=ImportDetail, status_code=201)
def upload(
    file: UploadFile = File(),
    account_id: uuid.UUID | None = Form(default=None),
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> ImportDetail:
    data = file.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise bad_request(f"Die Datei ist größer als {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    return imports.detail(db, principal, imports.upload(db, principal, data, file.filename, account_id))


@router.get("/imports/{import_id}", response_model=ImportDetail)
def detail(import_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> ImportDetail:
    return imports.detail(db, principal, import_id)


@router.get("/imports/{import_id}/file")
def download(import_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> Response:
    data, name, mime = imports.download(db, principal, import_id)
    return attachment(data, name, mime)


@router.put("/imports/{import_id}/mapping", response_model=ImportDetail)
def set_mapping(
    import_id: uuid.UUID, body: MappingIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> ImportDetail:
    imports.set_mapping(db, principal, import_id, body.version, body.mapping)
    return imports.detail(db, principal, import_id)


@router.put("/imports/{import_id}/rows/{row_id}", response_model=ImportDetail)
def set_decision(
    import_id: uuid.UUID,
    row_id: uuid.UUID,
    body: DecisionIn,
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> ImportDetail:
    imports.set_decision(db, principal, import_id, row_id, body.version, body.decision)
    return imports.detail(db, principal, import_id)


@router.post("/imports/{import_id}/apply", response_model=ImportDetail)
def apply(
    import_id: uuid.UUID, body: ApplyIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> ImportDetail:
    imports.apply(db, principal, import_id, body.version, body.confirm)
    return imports.detail(db, principal, import_id)


@router.post("/imports/{import_id}/revert", response_model=ImportDetail)
def revert(
    import_id: uuid.UUID, body: ApplyIn, principal: Principal = Depends(_write), db: Session = Depends(get_db)
) -> ImportDetail:
    imports.revert(db, principal, import_id, body.version)
    return imports.detail(db, principal, import_id)


@router.delete("/imports/{import_id}", response_model=Message)
def discard(
    import_id: uuid.UUID,
    version: int = Query(),
    principal: Principal = Depends(_write),
    db: Session = Depends(get_db),
) -> Message:
    imports.discard(db, principal, import_id, version)
    return Message(message="Die Datei wurde verworfen. Gebucht wurde nichts.")
