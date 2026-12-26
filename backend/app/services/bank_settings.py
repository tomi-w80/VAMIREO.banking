"""Bankenliste, FinTS-Produktnummer und Simulation (sys → Banking, B-F-01, B-F-13, B-F-15, B-G-06)."""

import base64
import uuid

from pydantic import BaseModel
from sqlalchemy import exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.errors import bad_request, conflict, not_found
from app.models import Bank, BankConnection, Setting
from app.schemas.banking import BankAdminOut, BankIn, BankingSettingsIn, BankingSettingsOut, BankUpdate
from app.services import audit

_KEY = "banking"
_CONTEXT = "banking-product"


class _Stored(BaseModel):
    product_enc: str | None = None
    simulation: bool = False


def _load(db: Session) -> tuple[_Stored, Setting | None]:
    row = db.get(Setting, _KEY)
    return _Stored.model_validate(row.value if row and isinstance(row.value, dict) else {}), row


def product_id(db: Session) -> str | None:
    stored, _ = _load(db)
    return decrypt_secret(base64.b64decode(stored.product_enc), _CONTEXT) if stored.product_enc else None


def simulation_enabled(db: Session) -> bool:
    return _load(db)[0].simulation


def usable(db: Session, bank: Bank) -> bool:
    """Kann über diese Bank derzeit abgerufen werden?"""
    if not bank.is_active:
        return False
    return simulation_enabled(db) if bank.kind == "simulation" else product_id(db) is not None


def get(db: Session) -> BankingSettingsOut:
    stored, row = _load(db)
    number = product_id(db)
    # Nur die letzten Stellen: genug, um die Nummer wiederzuerkennen
    return BankingSettingsOut(
        product_set=number is not None,
        product_masked=f"••••{number[-4:]}" if number and len(number) >= 12 else "••••" if number else None,
        simulation=stored.simulation,
        version=row.version if row else 0,
    )


def save(db: Session, principal: Principal, data: BankingSettingsIn) -> BankingSettingsOut:
    stored, row = _load(db)
    if data.version != (row.version if row else 0):
        raise conflict()
    changed = []
    if data.product is not None:
        stored.product_enc = base64.b64encode(encrypt_secret(data.product, _CONTEXT)).decode() if data.product else None
        changed.append("product")
    if data.simulation != stored.simulation:
        stored.simulation = data.simulation
        changed.append("simulation")
    if changed:
        if row is None:
            db.add(Setting(key=_KEY, value=stored.model_dump(), updated_by=principal.user.id))
        else:
            row.value, row.updated_by = stored.model_dump(), principal.user.id
        audit.record(db, "banking.settings.updated", principal.actor, details={"changed": changed})
        db.commit()
    return get(db)


# ------------------------------------------------------------------------------------------------- Bankenliste


def list_banks(db: Session) -> list[BankAdminOut]:
    counts = dict(
        db.execute(select(BankConnection.bank_id, func.count()).group_by(BankConnection.bank_id)).tuples().all()
    )
    banks = db.scalars(select(Bank).order_by(Bank.kind, func.lower(Bank.name)))
    return [BankAdminOut.model_validate({**b.__dict__, "connections": counts.get(b.id, 0)}) for b in banks]


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "uq_banks_blz" in str(exc.orig):
            raise bad_request("Diese Bankleitzahl ist schon vorhanden.", {"blz": "Bereits vorhanden"}) from None
        raise


def create_bank(db: Session, principal: Principal, data: BankIn) -> None:
    bank = Bank(kind="fints", **data.model_dump())
    db.add(bank)
    _flush(db)
    audit.record(db, "bank.created", principal.actor, object_type="bank", object_id=bank.id)
    db.commit()


def _bank(db: Session, bank_id: uuid.UUID, version: int) -> Bank:
    bank = db.get(Bank, bank_id)
    if bank is None:
        raise not_found()
    if bank.version != version:
        raise conflict(extra={"current_version": bank.version})
    return bank


def update_bank(db: Session, principal: Principal, bank_id: uuid.UUID, data: BankUpdate) -> None:
    bank = _bank(db, bank_id, data.version)
    values = data.model_dump(exclude={"version"})
    if bank.kind == "simulation":
        values = {"is_active": data.is_active}
    changed = [k for k, v in values.items() if getattr(bank, k) != v]
    if not changed:
        return
    for k in changed:
        setattr(bank, k, values[k])
    _flush(db)
    if {"url", "blz"} & set(changed):
        # Eine gespeicherte PIN darf nie ohne Zutun der Person an eine neue Adresse gehen
        db.execute(
            update(BankConnection)
            .where(BankConnection.bank_id == bank.id)
            .values(status="halted", halt_reason="bank_changed", pin_enc=None, state_enc=None)
        )
    audit.record(
        db, "bank.updated", principal.actor, object_type="bank", object_id=bank.id, details={"changed": sorted(changed)}
    )
    db.commit()


def delete_bank(db: Session, principal: Principal, bank_id: uuid.UUID, version: int) -> None:
    bank = _bank(db, bank_id, version)
    if bank.kind == "simulation":
        raise bad_request("Die Simulationsbank lässt sich nur ausschalten.")
    if db.scalar(select(exists().where(BankConnection.bank_id == bank.id))):
        raise bad_request("Zu dieser Bank gibt es noch Zugänge. Sie können die Bank ausschalten statt löschen.")
    audit.record(db, "bank.deleted", principal.actor, object_type="bank", object_id=bank.id)
    db.delete(bank)
    db.commit()
