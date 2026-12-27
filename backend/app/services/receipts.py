"""Belege an Buchungen: PDF und Bilder, verschlüsselt abgelegt (B-C-10)."""

import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.core.ids import uuid7
from app.models import Receipt
from app.schemas.transactions import TransactionOut
from app.services import files, transactions, transfers

MAX_PER_TRANSACTION = 20
MAX_BYTES = 10 * 1024 * 1024


def _mime(data: bytes) -> str:
    """Art am Inhalt erkennen, nicht an Endung oder Browserangabe (TA-X02)."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    raise bad_request("Als Beleg sind PDF, JPEG, PNG und WebP möglich.", code="unreadable")


def add(
    db: Session, principal: Principal, transaction_id: uuid.UUID, data: bytes, file_name: str | None
) -> TransactionOut:
    tx, account = transactions.get_transaction(db, principal, transaction_id, "edit")
    transactions.require_active(account)
    if tx.pending:
        raise bad_request("Der Umsatz ist erst vorgemerkt. Belege sind möglich, sobald er gebucht ist.")
    if not data:
        raise bad_request("Die Datei ist leer.")
    if len(data) > MAX_BYTES:
        raise bad_request(f"Die Datei ist größer als {MAX_BYTES // (1024 * 1024)} MB.")
    mime = _mime(data)
    if (db.scalar(select(func.count()).where(Receipt.transaction_id == tx.id)) or 0) >= MAX_PER_TRANSACTION:
        raise bad_request(f"Eine Buchung kann höchstens {MAX_PER_TRANSACTION} Belege haben.")
    digest = hashlib.sha256(data).hexdigest()
    if db.scalar(select(Receipt.id).where(Receipt.transaction_id == tx.id, Receipt.file_sha256 == digest)):
        raise bad_request("Diese Datei hängt schon an der Buchung.")
    files.check_virus(data)
    receipt = Receipt(
        id=uuid7(),
        transaction_id=tx.id,
        file_name=files.clean_name(file_name, "Beleg"),
        mime=mime,
        file_size=len(data),
        file_sha256=digest,
        created_by=principal.user.id,
    )
    db.add(receipt)
    transfers.touch(tx)
    transactions.record(db, principal, "receipt_added", tx, receipt_id=str(receipt.id))
    files.store(receipt.id, data, "receipt")
    try:
        db.commit()
    except Exception:
        files.remove(receipt.id, "receipt")
        raise
    db.refresh(tx, ["receipts"])
    return transactions.one_out(db, principal, tx)


def _get(db: Session, principal: Principal, receipt_id: uuid.UUID, minimum: str) -> Receipt:
    receipt = db.get(Receipt, receipt_id)
    if receipt is None:
        raise not_found()
    transactions.get_transaction(db, principal, receipt.transaction_id, minimum)
    return receipt


def download(db: Session, principal: Principal, receipt_id: uuid.UUID) -> tuple[bytes, str, str]:
    receipt = _get(db, principal, receipt_id, "view")
    data = files.load(receipt.id, "receipt")
    if hashlib.sha256(data).hexdigest() != receipt.file_sha256:
        raise bad_request("Die Prüfsumme des Belegs stimmt nicht.", code="checksum")
    return data, receipt.file_name, receipt.mime


def delete(db: Session, principal: Principal, receipt_id: uuid.UUID) -> TransactionOut:
    receipt = _get(db, principal, receipt_id, "edit")
    tx, account = transactions.get_transaction(db, principal, receipt.transaction_id, "edit")
    transactions.require_active(account)
    db.delete(receipt)
    transfers.touch(tx)
    transactions.record(db, principal, "receipt_removed", tx, receipt_id=str(receipt_id))
    db.commit()
    files.remove(receipt_id, "receipt")
    db.refresh(tx, ["receipts"])
    return transactions.one_out(db, principal, tx)
