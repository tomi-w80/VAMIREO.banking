"""Vollständiger Export des Haushalts in offenen Formaten (B-M-03).

Eine ZIP-Datei mit den Umsätzen als CSV, allen fachlichen Tabellen als JSON und den Originaldateien. Sie entsteht beim
Herunterladen Stück für Stück, liegt also nie unverschlüsselt auf dem Server. Zugangsdaten sind nicht enthalten: Die
Spalten stehen hier einzeln oder sind binär und damit ausgeschlossen.
"""

import json
import uuid
import zipfile
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import IO, Any, cast

from sqlalchemy import LargeBinary, Select, Table, or_, select
from sqlalchemy.orm import Session

from app.authz.accounts import sees_all
from app.authz.principal import Principal
from app.core.errors import AppError, forbidden
from app.core.time import BERLIN, utcnow
from app.db.session import get_sessionmaker
from app.models import (
    Account,
    AccountAccess,
    AccountAlert,
    AccountInbox,
    BalanceSnapshot,
    Bank,
    BankConnection,
    BookingTemplate,
    Budget,
    Category,
    ConnectionAccount,
    HiddenRecurring,
    ImportProfile,
    Receipt,
    Rule,
    StatementImport,
    StatementImportRow,
    Transaction,
    TransactionPart,
    Transfer,
    TransferRejection,
    User,
)
from app.services import audit, exports, files, transactions
from app.version import __version__

#: Tabelle → ausgewählte Spalten; ``None``: alle, außer binären
TABLES: tuple[tuple[Any, tuple[str, ...] | None], ...] = (
    (User, ("id", "username", "first_name", "last_name", "email", "is_active")),
    (Account, None),
    (AccountAccess, None),
    (Category, None),
    (Transaction, None),
    (TransactionPart, None),
    (Transfer, None),
    (TransferRejection, None),
    (Rule, None),
    (Budget, None),
    (BookingTemplate, None),
    (AccountAlert, None),
    (HiddenRecurring, None),
    (StatementImport, None),
    (StatementImportRow, None),
    (ImportProfile, None),
    (AccountInbox, None),
    (Receipt, None),
    (BalanceSnapshot, None),
    (Bank, ("id", "name", "blz", "bic")),
    (BankConnection, ("id", "bank_id", "owner_id", "name", "schedule")),
    (ConnectionAccount, ("id", "connection_id", "iban", "product", "holder", "type", "account_id", "ignored")),
)

#: Persönliche Angaben, die auch Personen mit „Alle Konten“ bei anderen nicht sehen (B-A-06, B-N-02)
PERSONAL = (Budget, AccountAlert, HiddenRecurring)

README = """VAMIREO.banking {version} – vollständiger Export
Erstellt am {now:%d.%m.%Y um %H:%M} Uhr

umsaetze.csv           Alle Umsätze, je Teilbetrag eine Zeile. Öffnet sich in Excel und LibreOffice.
daten/*.json           Alle fachlichen Daten, je Tabelle eine Datei (UTF-8). Beträge stehen als Text.
                       Die Kennungen (id, account_id …) verbinden die Tabellen miteinander.
kontoauszuege/         Originaldateien der Importe, je Konto ein Ordner.
belege/                Belege, je Konto ein Ordner. Der Name beginnt mit dem Buchungstag.

Nicht enthalten sind Zugangsdaten der Banken, Passwörter, Systemeinstellungen, das Protokoll, die
Verlaufsdaten der Abrufe sowie persönliche Budgets, Hinweise und Bankzugänge anderer Personen.

ACHTUNG: Diese Datei ist nicht verschlüsselt. Bewahren Sie sie sicher auf und löschen Sie sie, wenn Sie sie
nicht mehr brauchen. Für eine Wiederherstellung ist sie nicht gedacht; dafür gibt es die Datensicherung.
"""


class _Sink:
    """Nimmt auf, was ``zipfile`` schreibt, bis es weitergereicht ist."""

    def __init__(self) -> None:
        self.chunks: list[bytes] = []

    def write(self, b: bytes, /) -> int:
        self.chunks.append(bytes(b))
        return len(b)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        out, self.chunks = b"".join(self.chunks), []
        return out


def _json(value: object) -> object:
    if isinstance(value, Decimal | uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def _columns(table: Table, wanted: tuple[str, ...] | None) -> list[Any]:
    return [table.c[k] for k in wanted] if wanted else [c for c in table.c if not isinstance(c.type, LargeBinary)]


def _safe(name: str) -> str:
    """Als Datei- oder Ordnername überall verwendbar."""
    cleaned = "".join("_" if ch in '<>:"/\\|?*' or not ch.isprintable() else ch for ch in name)
    return cleaned.strip(" .")[:120] or "ohne Namen"


def start(db: Session, principal: Principal) -> str:
    """Berechtigung prüfen und Export protokollieren; gibt den Dateinamen zurück."""
    if not sees_all(principal.permissions):
        raise forbidden()
    audit.record(db, "household.exported", principal.actor, object_type="household")
    db.commit()
    return f"VAMIREO.banking-Export-{utcnow().astimezone(BERLIN):%Y-%m-%d}.zip"


def stream(principal: Principal) -> Iterator[bytes]:
    """Eigene Sitzung mit einheitlichem Stand: Der Abruf überdauert die Sitzung der Anfrage."""
    db = get_sessionmaker()()
    try:
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        sink = _Sink()
        with zipfile.ZipFile(cast(IO[bytes], sink), "w", zipfile.ZIP_DEFLATED) as zf:
            for _ in _write(db, principal, zf):
                if data := sink.take():
                    yield data
        yield sink.take()
    finally:
        db.rollback()
        db.close()


def _write(db: Session, principal: Principal, zf: zipfile.ZipFile) -> Iterator[None]:
    now = utcnow().astimezone(BERLIN)
    zf.writestr("LIESMICH.txt", README.format(version=__version__, now=now).replace("\n", "\r\n"))
    yield
    with zf.open("umsaetze.csv", "w", force_zip64=True) as f:
        for data in exports.transactions_csv(db, principal, transactions.Filter()):
            f.write(data)
            yield
    for model, wanted in TABLES:
        stmt = select(*_columns(model.__table__, wanted)).order_by(*model.__table__.primary_key.columns)
        if model in PERSONAL:
            stmt = stmt.where(or_(model.user_id.is_(None), model.user_id == principal.user.id))
        if model is BankConnection:
            stmt = stmt.where(BankConnection.owner_id == principal.user.id)
        if model is ConnectionAccount:
            # Von Zugängen anderer nur, was einem Konto des Haushalts zugeordnet ist (B-F-10)
            own = select(BankConnection.id).where(BankConnection.owner_id == principal.user.id)
            used = ConnectionAccount.account_id.is_not(None)
            stmt = stmt.where(or_(ConnectionAccount.connection_id.in_(own), used))
        yield from _table(db, zf, model.__table__.name, stmt)
    names = {a.id: a.name for a in db.scalars(select(Account))}
    # Gleich benannte Konten bekommen eigene Ordner
    folders = {i: _safe(n) if list(names.values()).count(n) == 1 else f"{_safe(n)} {str(i)[-6:]}"
               for i, n in names.items()}  # fmt: skip
    imports = select(StatementImport.id, StatementImport.account_id, StatementImport.created_at,
                     StatementImport.file_name)  # fmt: skip
    for file_id, account_id, at, name in db.execute(imports.order_by(StatementImport.id)).tuples().all():
        path = f"kontoauszuege/{folders[account_id]}/{at:%Y-%m-%d}_{str(file_id)[-6:]}_{_safe(name)}"
        yield from _file(zf, path, file_id, "import")
    receipts = select(Receipt.id, Transaction.account_id, Transaction.booking_date, Receipt.file_name)
    receipts = receipts.join(Transaction, Transaction.id == Receipt.transaction_id).order_by(Receipt.id)
    for file_id, account_id, day, name in db.execute(receipts).tuples().all():
        path = f"belege/{folders[account_id]}/{day:%Y-%m-%d}_{str(file_id)[-6:]}_{_safe(name)}"
        yield from _file(zf, path, file_id, "receipt")


def _table(db: Session, zf: zipfile.ZipFile, name: str, stmt: Select[Any]) -> Iterator[None]:
    with zf.open(f"daten/{name}.json", "w", force_zip64=True) as fh:
        fh.write(b"[")
        for n, row in enumerate(db.execute(stmt, execution_options={"yield_per": 500}).mappings()):
            line = json.dumps(dict(row), default=_json, ensure_ascii=False)
            fh.write((",\n" if n else "\n").encode() + line.encode())
            if n % 500 == 0:
                yield
        fh.write(b"\n]\n")
    yield


def _file(zf: zipfile.ZipFile, path: str, file_id: uuid.UUID, kind: files.Kind) -> Iterator[None]:
    try:
        data = files.load(file_id, kind)
    except AppError:
        # Eine fehlende Datei soll den Export der übrigen nicht verhindern
        zf.writestr(f"{path}.FEHLT.txt", "Diese Datei fehlt in der Ablage des Servers.\r\n")
        yield
        return
    zf.writestr(path, data)
    yield
