"""Verschlüsselte Ablage von Kontoauszügen und Belegen mit Virenprüfung (B-I-04, B-C-10, TA-X02, TA-B02)."""

import logging
import os
import time
import uuid
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.core.errors import AppError, bad_request
from app.models import Receipt, StatementImport, Transaction
from app.services import clamav

log = logging.getLogger(__name__)


Kind = Literal["import", "receipt"]
_IDS = {"import": StatementImport.id, "receipt": Receipt.id}


def _path(file_id: uuid.UUID, kind: Kind) -> Path:
    return get_settings().documents_dir / f"{kind}s" / f"{file_id}.enc"


def clean_name(name: str | None, default: str) -> str:
    """Nur der Dateiname, ohne Pfad und Steuerzeichen."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    return "".join(ch for ch in base if ch.isprintable()).strip()[:255] or default


def check_virus(data: bytes) -> None:
    """Ohne Ergebnis des Virenscanners wird nichts angenommen."""
    try:
        result = clamav.scan(data)
    except clamav.ScannerUnavailable:
        raise AppError(
            503,
            "scanner_unavailable",
            "Der Virenscanner ist gerade nicht erreichbar. Bitte versuchen Sie es in einigen Minuten erneut.",
        ) from None
    if not result.clean:
        log.warning("Datei wegen Virenfund abgelehnt", extra={"signature": result.signature})
        raise bad_request("Der Virenscanner hat die Datei abgelehnt. Sie wurde nicht gespeichert.", code="virus_found")


def store(file_id: uuid.UUID, data: bytes, kind: Kind = "import") -> None:
    path = _path(file_id, kind)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(encrypt_bytes(data, f"{kind}:{file_id}"))
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)


def load(file_id: uuid.UUID, kind: Kind = "import") -> bytes:
    try:
        return decrypt_bytes(_path(file_id, kind).read_bytes(), f"{kind}:{file_id}")
    except FileNotFoundError:
        log.error("Datei fehlt in der Ablage", extra={"file_id": str(file_id)})
        raise AppError(500, "file_missing", "Die Originaldatei fehlt in der Ablage.") from None


def remove(file_id: uuid.UUID, kind: Kind = "import") -> None:
    _path(file_id, kind).unlink(missing_ok=True)


def receipt_ids(db: Session, condition: ColumnElement[bool]) -> list[uuid.UUID]:
    """Belege der Buchungen, für die ``condition`` gilt.

    Vor dem Löschen abfragen; die Dateien fallen erst nach dem Festschreiben weg.
    """
    stmt = select(Receipt.id).join(Transaction, Transaction.id == Receipt.transaction_id)
    return list(db.scalars(stmt.where(condition)))


def remove_receipts(ids: Iterable[uuid.UUID]) -> None:
    for i in ids:
        remove(i, "receipt")


def sweep(db: Session, older_than: float = 3600.0) -> int:
    """Dateien ohne Eintrag in der Datenbank entfernen, etwa nach dem Wegfall einer angelegten Gegenbuchung.

    Jüngere Dateien bleiben: Sie entstehen kurz vor dem Festschreiben ihres Eintrags.
    """
    removed = 0
    limit = time.time() - older_than
    for kind, column in _IDS.items():
        found = {}
        for path in (get_settings().documents_dir / f"{kind}s").glob("*.*"):
            if path.suffix in (".enc", ".tmp") and path.stat().st_mtime < limit:
                try:
                    found[path] = uuid.UUID(path.stem)
                except ValueError:
                    continue
        known = set(db.scalars(select(column))) if found else set()
        for path, file_id in found.items():
            if path.suffix == ".tmp" or file_id not in known:
                path.unlink(missing_ok=True)
                removed += 1
    return removed
