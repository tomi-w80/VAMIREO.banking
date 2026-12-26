"""Verschlüsselte Ablage importierter Dateien mit Virenprüfung (B-I-04, TA-X02, TA-B02)."""

import logging
import os
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.core.errors import AppError, bad_request
from app.services import clamav

log = logging.getLogger(__name__)


def _path(file_id: uuid.UUID) -> Path:
    return get_settings().documents_dir / "imports" / f"{file_id}.enc"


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
        log.warning("Importdatei wegen Virenfund abgelehnt", extra={"signature": result.signature})
        raise bad_request("Der Virenscanner hat die Datei abgelehnt. Sie wurde nicht gespeichert.", code="virus_found")


def store(file_id: uuid.UUID, data: bytes) -> None:
    path = _path(file_id)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(encrypt_bytes(data, f"import:{file_id}"))
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)


def load(file_id: uuid.UUID) -> bytes:
    try:
        return decrypt_bytes(_path(file_id).read_bytes(), f"import:{file_id}")
    except FileNotFoundError:
        log.error("Importdatei fehlt in der Ablage", extra={"file_id": str(file_id)})
        raise AppError(500, "file_missing", "Die Originaldatei fehlt in der Ablage.") from None


def remove(file_id: uuid.UUID) -> None:
    _path(file_id).unlink(missing_ok=True)
