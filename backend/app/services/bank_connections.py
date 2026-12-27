"""Bankzugänge und die Zuordnung der gemeldeten Konten (B-F-02 bis B-F-04, B-F-09, B-F-10, B-K-04, B-K-05, B-R-05).

Einen Zugang verwaltet und benutzt nur die Person, die ihn angelegt hat. Wer ein Konto sehen darf, entscheidet allein
die Freigabe des Kontos; der Zugang ändert daran nichts.
"""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404, visible_accounts
from app.authz.principal import Principal
from app.banking.base import MESSAGES
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.time import berlin_today, utcnow
from app.models import (
    OPEN_RUNS,
    Account,
    AccountAccess,
    Bank,
    BankConnection,
    ConnectionAccount,
    SyncRun,
    User,
)
from app.schemas.banking import (
    AccountDecision,
    AccountRef,
    BankOut,
    ConnectionAccountOut,
    ConnectionIn,
    ConnectionOut,
    ConnectionUpdate,
)
from app.services import accounts as account_svc
from app.services import audit, bank_booking, bank_settings

LIMIT = 20


def context(connection_id: uuid.UUID, field: str) -> str:
    """Bindet jeden verschlüsselten Wert an Zugang und Feld; vertauschte Werte lassen sich nicht entschlüsseln."""
    return f"bank-connection:{connection_id}:{field}"


def seal(connection_id: uuid.UUID, field: str, value: str) -> bytes:
    return encrypt_secret(value, context(connection_id, field))


def unseal(connection_id: uuid.UUID, field: str, blob: bytes | None) -> str | None:
    return decrypt_secret(blob, context(connection_id, field)) if blob else None


def _mask(value: str) -> str:
    return f"••••{value[-3:]}" if len(value) > 6 else "••••"


def selectable_banks(db: Session) -> list[BankOut]:
    has_product = bank_settings.product_id(db) is not None
    simulation = bank_settings.simulation_enabled(db)
    return [
        BankOut(
            id=b.id,
            name=b.name,
            blz=b.blz,
            login_label=b.login_label,
            hint=b.hint,
            simulation=b.kind == "simulation",
            ready=has_product or b.kind == "simulation",
        )
        for b in db.scalars(select(Bank).where(Bank.is_active.is_(True)).order_by(Bank.kind, func.lower(Bank.name)))
        if b.kind != "simulation" or simulation
    ]


# ------------------------------------------------------------------------------------------------- Ausgabe


def _account_out(
    ca: ConnectionAccount, known: dict[uuid.UUID, tuple[Account, str]], by_iban: dict[str, Account], own: bool
) -> ConnectionAccountOut | None:
    linked = known.get(ca.account_id) if ca.account_id else None
    if not own and linked is None:
        return None
    match = by_iban.get(ca.iban or "") if own and ca.account_id is None else None
    return ConnectionAccountOut(
        id=ca.id,
        iban=ca.iban,
        product=ca.product,
        holder=ca.holder,
        type=ca.type,
        can_balance=ca.can_balance,
        can_transactions=ca.can_transactions,
        state="linked" if ca.account_id else "ignored" if ca.ignored else "open",
        account=AccountRef(id=linked[0].id, name=linked[0].name) if linked else None,
        suggestion=AccountRef(id=match.id, name=match.name) if match else None,
        missing=ca.missing_since is not None,
        last_success_at=ca.last_success_at,
    )


def list_connections(db: Session, principal: Principal) -> list[ConnectionOut]:
    known = {a.id: (a, level) for a, level in db.execute(visible_accounts(principal)).tuples()}
    taken = set(db.scalars(select(ConnectionAccount.account_id).where(ConnectionAccount.account_id.is_not(None))))
    by_iban = {
        a.iban: a
        for a, level in known.values()
        if a.iban and level == "manage" and a.id not in taken and a.archived_at is None
    }
    runs = dict(
        db.execute(select(SyncRun.connection_id, SyncRun.id).where(SyncRun.status.in_(OPEN_RUNS))).tuples().all()
    )
    rows = db.execute(
        select(BankConnection, User)
        .join(User, User.id == BankConnection.owner_id)
        .order_by(BankConnection.owner_id != principal.user.id, func.lower(BankConnection.name), BankConnection.id)
    ).tuples()
    out = []
    for c, owner in rows:
        own = c.owner_id == principal.user.id
        found = [_account_out(ca, known, by_iban, own) for ca in c.accounts]
        listed = [a for a in found if a]
        if not own and not listed:
            # Ohne ein sichtbares Konto bleibt der Zugang unerwähnt (B-R-06)
            continue
        item = ConnectionOut(
            id=c.id,
            name=c.name if own else c.bank.name,
            bank_name=c.bank.name,
            login_label=c.bank.login_label,
            simulation=c.bank.kind == "simulation",
            owner_name=owner.display_name,
            is_own=own,
            status=c.status,
            halt_message=MESSAGES.get(c.halt_reason or "") if c.status == "halted" else None,
            approval_needed=c.approval_needed,
            last_success_at=c.last_success_at,
            schedule=c.schedule if own else [],
            accounts=listed,
            version=c.version,
        )
        if own:
            item.login_masked = _mask(unseal(c.id, "login", c.login_enc) or "")
            item.pin_saved = c.pin_enc is not None
            item.tan_method, item.tan_medium = c.tan_method_name, c.tan_medium
            item.open_run = runs.get(c.id)
        out.append(item)
    return out


def get(db: Session, principal: Principal, connection_id: uuid.UUID) -> ConnectionOut:
    db.expire_all()
    found = next((c for c in list_connections(db, principal) if c.id == connection_id), None)
    if found is None:
        raise not_found()
    return found


# ------------------------------------------------------------------------------------------------- Pflege


def own(db: Session, principal: Principal, connection_id: uuid.UUID, version: int | None = None) -> BankConnection:
    """Zugang der angemeldeten Person. Fremde Zugänge sind auch für Berechtigte nicht erreichbar (B-F-10)."""
    c = db.get(BankConnection, connection_id)
    if c is None or c.owner_id != principal.user.id:
        raise not_found()
    if version is not None and c.version != version:
        raise conflict(extra={"current_version": c.version})
    return c


def _no_open_run(db: Session, c: BankConnection) -> None:
    if db.scalar(select(SyncRun.id).where(SyncRun.connection_id == c.id, SyncRun.status.in_(OPEN_RUNS))):
        raise bad_request("Für diesen Zugang läuft gerade ein Abruf. Bitte warten Sie, bis er beendet ist.")


def _audit(db: Session, principal: Principal, action: str, c: BankConnection, **details: object) -> None:
    audit.record(
        db, f"bank.connection.{action}", principal.actor, object_type="bank_connection", object_id=c.id, details=details
    )


def create(db: Session, principal: Principal, data: ConnectionIn) -> uuid.UUID:
    bank = db.get(Bank, data.bank_id)
    if bank is None or not bank.is_active or (bank.kind == "simulation" and not bank_settings.simulation_enabled(db)):
        raise bad_request("Diese Bank steht nicht zur Auswahl.", {"bank_id": "Bitte Bank wählen"})
    if not bank_settings.usable(db, bank):
        raise bad_request(MESSAGES["no_product"], code="no_product")
    mine = list(db.scalars(select(BankConnection).where(BankConnection.owner_id == principal.user.id)))
    if len(mine) >= LIMIT:
        raise bad_request(f"Es sind höchstens {LIMIT} Zugänge möglich.")
    if any(c.bank_id == bank.id and unseal(c.id, "login", c.login_enc) == data.login for c in mine):
        raise bad_request("Für diese Kennung gibt es schon einen Zugang.", {"login": "Bereits vorhanden"})
    new_id = uuid.uuid4()
    c = BankConnection(
        id=new_id,
        bank_id=bank.id,
        owner_id=principal.user.id,
        name=data.name or bank.name,
        login_enc=seal(new_id, "login", data.login),
        customer_enc=seal(new_id, "customer", data.customer) if data.customer else None,
        schedule=[],
    )
    db.add(c)
    db.flush()
    _audit(db, principal, "created", c, bank_id=str(bank.id))
    db.commit()
    return new_id


def update(db: Session, principal: Principal, connection_id: uuid.UUID, data: ConnectionUpdate) -> None:
    c = own(db, principal, connection_id, data.version)
    _no_open_run(db, c)
    changed = []
    if data.name != c.name:
        c.name = data.name
        changed.append("name")
    if data.schedule != c.schedule:
        if data.schedule and c.pin_enc is None:
            raise bad_request(
                "Der automatische Abruf braucht eine gespeicherte PIN. Speichern Sie sie beim nächsten Abruf.",
                {"schedule": "PIN nicht gespeichert"},
            )
        # Eine heute schon verstrichene Uhrzeit löst nicht sofort einen Abruf aus
        c.schedule, c.last_scheduled_at = data.schedule, utcnow()
        changed.append("schedule")
    new_login = data.login is not None and data.login != unseal(c.id, "login", c.login_enc)
    new_customer = data.customer is not None and data.customer != unseal(c.id, "customer", c.customer_enc)
    if new_login or new_customer:
        # PIN, Systemkennung und Verfahren gehören zur alten Kennung
        if new_login and data.login:
            c.login_enc = seal(c.id, "login", data.login)
        if new_customer and data.customer:
            c.customer_enc = seal(c.id, "customer", data.customer)
        c.pin_enc = c.state_enc = None
        c.status, c.halt_reason = "new", None
        changed.append("login")
    if new_login or new_customer or data.reset_method:
        c.tan_method = c.tan_method_name = c.tan_medium = c.state_enc = None
        changed.append("method")
    if changed:
        db.flush()
        _audit(db, principal, "updated", c, changed=sorted(changed))
        db.commit()


def forget_pin(db: Session, principal: Principal, connection_id: uuid.UUID) -> None:
    """Gespeicherte PIN löschen (B-F-09). Der Zeitplan endet damit."""
    c = own(db, principal, connection_id)
    if c.pin_enc is None:
        return
    c.pin_enc, c.schedule = None, []
    db.flush()
    _audit(db, principal, "pin_deleted", c)
    db.commit()


def delete(db: Session, principal: Principal, connection_id: uuid.UUID, version: int) -> None:
    """Zugang löschen. Konten und Buchungen bleiben als Offline-Konten (B-K-04)."""
    c = own(db, principal, connection_id, version)
    _no_open_run(db, c)
    for ca in c.accounts:
        if ca.account_id:
            bank_booking.drop_pending(db, ca.account_id)
    _audit(db, principal, "deleted", c)
    db.delete(c)
    db.commit()


# ------------------------------------------------------------------------------------------------- Kontenzuordnung


def decide(
    db: Session, principal: Principal, connection_id: uuid.UUID, ca_id: uuid.UUID, data: AccountDecision
) -> None:
    """Gemeldetes Konto neu anlegen, verbinden, nicht verwenden oder die Entscheidung zurücknehmen (B-F-02)."""
    c = own(db, principal, connection_id)
    _no_open_run(db, c)
    ca = db.get(ConnectionAccount, ca_id, with_for_update=True)
    if ca is None or ca.connection_id != c.id:
        raise not_found()
    if data.action in ("create", "link") and ca.account_id:
        raise bad_request("Dieses Konto ist schon verbunden.")
    if data.action == "reset" or data.action == "ignore":
        if ca.account_id:
            # Vorgemerkte Umsätze würden ohne Abruf nie gebucht
            bank_booking.drop_pending(db, ca.account_id)
        ca.account_id, ca.ignored, ca.derive_opening = None, data.action == "ignore", False
    elif data.action == "create":
        _create_account(db, principal, c, ca, data.name)
    else:
        _link(db, principal, c, ca, data.account_id)
    if data.action in ("create", "link"):
        ca.synced_until = ca.last_success_at = None
        ca.ignored = False
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "uq_connection_accounts_account_id" in str(exc.orig):
            raise bad_request("Dieses Konto wird schon über einen anderen Zugang abgerufen.") from None
        raise
    _audit(db, principal, f"account_{data.action}", c, account_id=str(ca.account_id) if ca.account_id else None)
    db.commit()


def _create_account(
    db: Session, principal: Principal, c: BankConnection, ca: ConnectionAccount, name: str | None
) -> None:
    if "accounts.create" not in principal.permissions:
        raise forbidden("Ihre Rolle erlaubt nicht, Konten anzulegen. Sie können ein vorhandenes Konto verbinden.")
    if ca.currency != "EUR":
        raise bad_request("Konten in anderer Währung als Euro werden noch nicht unterstützt.")
    simulated = c.bank.kind == "simulation"
    account = Account(
        name=name or ca.product or c.bank.name,
        type=ca.type,
        bank_name=c.bank.name,
        holder=ca.holder,
        iban=ca.iban,
        opening_balance=0,
        opening_date=berlin_today() - timedelta(days=1),
        currency="EUR",
        include_in_total=not simulated,
        simulated=simulated,
        created_by=principal.user.id,
    )
    account.access.append(AccountAccess(user_id=principal.user.id, level="manage", granted_by=principal.user.id))
    db.add(account)
    account_svc.flush(db, principal, ca.iban)
    ca.account_id, ca.derive_opening = account.id, True
    audit.record(
        db, "account.created", principal.actor, object_type="account", object_id=account.id, details={"type": ca.type}
    )


def _link(
    db: Session, principal: Principal, c: BankConnection, ca: ConnectionAccount, account_id: uuid.UUID | None
) -> None:
    if account_id is None:
        raise bad_request("Bitte wählen Sie ein Konto.", {"account_id": "Bitte Konto wählen"})
    account, _ = account_or_404(db, principal, account_id, "manage")
    if account.archived_at:
        raise bad_request("Dieses Konto ist archiviert.")
    if account.simulated != (c.bank.kind == "simulation"):
        raise bad_request("Simulierte und echte Konten lassen sich nicht verbinden.")
    if account.iban and ca.iban and account.iban != ca.iban:
        raise bad_request("Die IBAN des Kontos weicht von der IBAN ab, die die Bank meldet.")
    if not account.iban and ca.iban:
        account.iban = ca.iban
        account_svc.flush(db, principal, ca.iban)
    ca.account_id, ca.derive_opening = account.id, False
