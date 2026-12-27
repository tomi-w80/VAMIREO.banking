"""Überwachte Importordner auf dem Server (B-I-06).

Je Konto gibt es höchstens einen Unterordner von ``/data/inbox``. Der Hintergrunddienst liest neue Dateien wie beim
Hochladen von Hand ein, mit den aktuellen Rechten der Person, die den Ordner eingerichtet hat. Danach liegt die Datei im
Unterordner „eingelesen“ oder „fehler“; gelöscht wird nie etwas.
"""

import hashlib
import logging
import os
import stat
import time
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404, sees_all
from app.authz.principal import Principal, load_principal
from app.core.config import get_settings
from app.core.errors import AppError, bad_request
from app.core.time import utcnow
from app.domain.bank_statements import MAX_FILE_BYTES
from app.models import Account, AccountInbox, StatementImport, User
from app.schemas.transactions import InboxIn, InboxOut
from app.services import audit, imports, notices

log = logging.getLogger(__name__)
DONE, FAILED = "eingelesen", "fehler"
#: So lange muss eine Datei unverändert sein; sonst wird sie vielleicht noch kopiert
SETTLED = 30.0
PER_RUN = 20


def available() -> bool:
    root = get_settings().inbox_dir
    return root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK)


def _prepare(folder: str) -> Path:
    path = get_settings().inbox_dir / folder
    for p in (path, path / DONE, path / FAILED):
        if not p.is_dir():
            p.mkdir()
            # Die Gruppe darf schreiben, damit eine Netzwerkfreigabe Dateien ablegen kann
            p.chmod(0o770)
    return path


def get_inbox(db: Session, principal: Principal, account_id: uuid.UUID) -> InboxOut:
    account_or_404(db, principal, account_id, "manage")
    row = db.get(AccountInbox, account_id)
    user = db.get(User, row.user_id) if row and row.user_id else None
    return InboxOut(
        available=available(),
        folder=row.folder if row else None,
        automatic=bool(row and row.automatic),
        last_file_at=row.last_file_at if row else None,
        last_error=row.last_error if row else None,
        set_by=user.display_name if user else None,
    )


def set_inbox(db: Session, principal: Principal, account_id: uuid.UUID, data: InboxIn) -> InboxOut:
    account, _ = account_or_404(db, principal, account_id, "manage")
    if account.archived_at is not None:
        raise bad_request("Das Konto ist archiviert.")
    if not available():
        raise bad_request("Der Importordner ist auf dem Server nicht eingerichtet oder nicht beschreibbar.")
    row = db.get(AccountInbox, account_id)
    if row is None:
        row = AccountInbox(account_id=account_id)
        db.add(row)
    if row.folder != data.folder and not sees_all(principal.permissions):
        if os.path.lexists(get_settings().inbox_dir / data.folder):
            # Ein vorhandener Ordner könnte Auszüge eines anderen Kontos enthalten oder noch bekommen (B-R-06)
            raise bad_request("Dieser Ordnername ist nicht verfügbar.", {"folder": "Nicht verfügbar"})
    row.folder, row.automatic, row.user_id, row.last_error = data.folder, data.automatic, principal.user.id, None
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        # Ohne Hinweis, welches Konto ihn benutzt (B-R-06)
        raise bad_request("Dieser Ordnername ist nicht verfügbar.", {"folder": "Nicht verfügbar"}) from None
    try:
        _prepare(data.folder)
    except OSError:
        db.rollback()
        raise bad_request("Der Ordner lässt sich auf dem Server nicht anlegen.", {"folder": "Nicht möglich"}) from None
    _record(db, principal, "configured", account_id)
    db.commit()
    return get_inbox(db, principal, account_id)


def remove_inbox(db: Session, principal: Principal, account_id: uuid.UUID) -> InboxOut:
    """Überwachung beenden. Ordner und Dateien bleiben auf dem Server."""
    account_or_404(db, principal, account_id, "manage")
    row = db.get(AccountInbox, account_id)
    if row:
        db.delete(row)
        _record(db, principal, "removed", account_id)
        db.commit()
    return get_inbox(db, principal, account_id)


def _record(db: Session, principal: Principal, action: str, account_id: uuid.UUID) -> None:
    # Ohne Ordnernamen: Er entspricht oft dem Kontonamen
    audit.record(db, f"inbox.{action}", principal.actor, object_type="account", object_id=account_id)


# ------------------------------------------------------------------------------------------------- Einlesen


def scan(db: Session) -> dict[str, int]:
    """Alle Ordner prüfen; ein Fehler bei einem Konto hält die übrigen nicht auf."""
    counts = {"read": 0, "applied": 0, "failed": 0}
    if not available():
        return counts
    rows = db.scalars(
        select(AccountInbox.account_id)
        .join(Account, Account.id == AccountInbox.account_id)
        .where(Account.archived_at.is_(None), AccountInbox.user_id.is_not(None))
    ).all()
    for account_id in rows:
        try:
            _scan_one(db, account_id, counts)
        except Exception:  # noqa: BLE001
            db.rollback()
            log.exception("Importordner konnte nicht gelesen werden", extra={"account_id": str(account_id)})
    return counts


def _waiting(path: Path) -> list[Path]:
    limit = time.time() - SETTLED
    found = []
    with os.scandir(path) as entries:
        for e in entries:
            # Versteckte und unfertige Dateien auslassen, Verknüpfungen nie folgen
            if e.name.startswith((".", "~")) or e.name.endswith((".part", ".tmp", ".crdownload")):
                continue
            if e.is_file(follow_symlinks=False) and e.stat(follow_symlinks=False).st_mtime < limit:
                found.append(Path(e.path))
    return sorted(found, key=lambda p: p.name)[:PER_RUN]


def _read(path: Path) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise bad_request("Das ist keine gewöhnliche Datei.")
        data = fh.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise bad_request(f"Die Datei ist größer als {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    return data


def _move(path: Path, folder: str) -> None:
    target_dir = path.parent / folder
    target, n = target_dir / path.name, 1
    while target.exists() or target.is_symlink():
        target = target_dir / f"{path.stem} ({n}){path.suffix}"
        n += 1
    path.rename(target)


def _scan_one(db: Session, account_id: uuid.UUID, counts: dict[str, int]) -> None:
    row = db.get(AccountInbox, account_id, with_for_update={"skip_locked": True}, populate_existing=True)
    user = db.get(User, row.user_id) if row and row.user_id else None
    if row is None or user is None:
        db.rollback()
        return
    folder, automatic, user_id = row.folder, row.automatic, user.id
    db.commit()  # Sperre freigeben: Ein Import schreibt mehrfach fest
    path = _prepare(folder)
    for file in _waiting(path):
        principal = load_principal(db, user)
        try:
            data = _read(file)
            account_or_404(db, principal, account_id, "edit")
            status, import_id = _import(db, principal, account_id, file.name, data, automatic)
        except AppError as exc:
            db.rollback()
            if exc.code == "scanner_unavailable":
                return  # beim nächsten Durchlauf erneut
            _failed(db, account_id, user_id, file, exc.message)
            counts["failed"] += 1
            continue
        _move(file, DONE)
        counts["read"] += 1
        counts["applied"] += status == "applied"
        current = db.get(AccountInbox, account_id)
        if current:
            current.last_file_at, current.last_error = utcnow(), None
        if status == "review":
            notices.send(db, user_id, "import_review", str(import_id), f"/import/{import_id}")
        db.commit()


def _failed(db: Session, account_id: uuid.UUID, user_id: uuid.UUID, file: Path, reason: str) -> None:
    _move(file, FAILED)
    now = utcnow()
    row = db.get(AccountInbox, account_id)
    if row:
        row.last_file_at, row.last_error = now, reason[:300]
    notices.send(db, user_id, "import_failed", f"{account_id}:{now.isoformat()}", f"/konten/{account_id}")
    db.commit()


def _import(
    db: Session, principal: Principal, account_id: uuid.UUID, name: str, data: bytes, automatic: bool
) -> tuple[str, uuid.UUID]:
    """Datei einlesen: ``applied`` übernommen, ``review`` zu prüfen, ``known`` schon vorhanden."""
    digest = hashlib.sha256(data).hexdigest()
    earlier = db.scalar(
        select(StatementImport.id)
        .where(StatementImport.account_id == account_id, StatementImport.file_sha256 == digest)
        .limit(1)
    )
    if earlier:
        return "known", earlier
    import_id = imports.upload(db, principal, data, name, account_id)
    if automatic and imports.apply_if_clean(db, principal, import_id):
        return "applied", import_id
    return "review", import_id
