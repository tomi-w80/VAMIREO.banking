"""Konten und Kontenfreigaben (B-K-01…07, B-R-02…08)."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.accounts import LEVEL_NAMES, RANK, account_or_404, max_level, sees_all, visible_accounts
from app.authz.principal import Principal, load_principal
from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.core.time import utcnow
from app.models import (
    Account,
    AccountAccess,
    BalanceSnapshot,
    BookingTemplate,
    ConnectionAccount,
    StatementImport,
    Transaction,
    User,
)
from app.schemas.accounts import (
    AccountBank,
    AccountIn,
    AccountList,
    AccountOut,
    GrantCell,
    HouseholdAccess,
    PersonOut,
    SharedAccount,
)
from app.services import audit, files, transfers

_FIELDS = tuple(AccountIn.model_fields)


Booked = tuple[Decimal | None, date | None, int]


def _booked(db: Session, account_ids: list[uuid.UUID]) -> dict[uuid.UUID, Booked]:
    """Summe und letzter Tag der Buchungen nach dem Anfangssaldo sowie Anzahl aller Buchungen je Konto.

    Ältere Buchungen sind im Anfangssaldo schon enthalten und ändern den Kontostand nicht (B-M-02). Vorgemerkte
    Umsätze sind noch nicht gebucht und zählen ebenfalls nicht (B-F-12).
    """
    counts = and_(Transaction.booking_date > Account.opening_date, Transaction.pending.is_(False))
    stmt = (
        select(
            Transaction.account_id,
            func.sum(Transaction.amount).filter(counts),
            func.max(Transaction.booking_date).filter(counts),
            func.count(),
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.account_id.in_(account_ids))
        .group_by(Transaction.account_id)
    )
    return {account_id: (total, last, n) for account_id, total, last, n in db.execute(stmt).tuples()}


Reported = tuple[AccountBank, bool]
_OFFLINE = AccountBank(
    online=False, last_success_at=None, balance=None, balance_date=None, reported_at=None, difference=None
)


def _reported(db: Session, account_ids: list[uuid.UUID]) -> dict[uuid.UUID, Reported]:
    """Stand des Bankabrufs je Konto: letzter gemeldeter Saldo und seine Abweichung vom berechneten (B-K-06).

    Der zweite Wert sagt, ob die Bank für das Konto auch Umsätze liefert.
    """
    links = {
        ca.account_id: ca
        for ca in db.scalars(select(ConnectionAccount).where(ConnectionAccount.account_id.in_(account_ids)))
    }
    latest = (
        select(BalanceSnapshot)
        .where(BalanceSnapshot.account_id.in_(account_ids))
        .distinct(BalanceSnapshot.account_id)
        .order_by(BalanceSnapshot.account_id, BalanceSnapshot.reported_at.desc())
        .subquery()
    )
    computed = (
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.account_id == Account.id,
            Transaction.pending.is_(False),
            Transaction.booking_date > Account.opening_date,
            Transaction.booking_date <= latest.c.balance_date,
        )
        .scalar_subquery()
    )
    stmt = select(
        Account.id,
        Account.opening_date,
        Account.opening_balance + computed,
        latest.c.amount,
        latest.c.balance_date,
        latest.c.reported_at,
    ).join(latest, latest.c.account_id == Account.id)
    balances = {row[0]: row[1:] for row in db.execute(stmt)}
    out: dict[uuid.UUID, Reported] = {}
    for account_id, ca in links.items():
        if account_id is None:
            continue
        opening, own, amount, day, at = balances.get(account_id, (None,) * 5)
        comparable = amount is not None and ca.can_transactions and day >= opening
        out[account_id] = (
            AccountBank(
                online=True,
                last_success_at=ca.last_success_at,
                balance=amount,
                balance_date=day,
                reported_at=at,
                difference=amount - own if comparable else None,
            ),
            ca.can_transactions,
        )
    return out


def to_out(account: Account, level: str, booked: Booked | None, reported: Reported | None) -> AccountOut:
    total, last, count = booked or (None, None, 0)
    bank, delivers = reported or (_OFFLINE, False)
    balance, day = account.opening_balance + (total or Decimal("0.00")), last or account.opening_date
    source = "computed" if last else "opening"
    if bank.balance is not None and bank.balance_date and not delivers and not count:
        # Die Bank meldet nur den Saldo, etwa bei Kreditkarten; ohne eigene Buchungen gilt dann dieser
        balance, day, source = bank.balance, bank.balance_date, "bank"
    return AccountOut.model_validate(
        {
            **{f: getattr(account, f) for f in _FIELDS},
            "id": account.id,
            "currency": account.currency,
            "balance": balance,
            "balance_date": day,
            "balance_source": source,
            "transactions": count,
            "bank": bank,
            "simulated": account.simulated,
            "archived_at": account.archived_at,
            "level": level,
            "version": account.version,
        }
    )


def list_accounts(db: Session, principal: Principal) -> AccountList:
    stmt = visible_accounts(principal).order_by(Account.group_name.nulls_last(), func.lower(Account.name), Account.id)
    rows = db.execute(stmt).tuples().all()
    ids = [account.id for account, _ in rows]
    booked, reported = _booked(db, ids), _reported(db, ids)
    items = [to_out(account, level, booked.get(account.id), reported.get(account.id)) for account, level in rows]
    counted = [a.balance for a in items if a.include_in_total and a.archived_at is None and not a.simulated]
    return AccountList(accounts=items, total=sum(counted, Decimal("0.00")), counted=len(counted))


def _iban_taken(db: Session, principal: Principal, iban: str) -> AppError:
    """Meldung zu einer doppelten IBAN. Ein nicht freigegebenes Konto wird nicht benannt (B-R-06)."""
    row = db.execute(visible_accounts(principal).where(Account.iban == iban)).first()
    if row is not None:
        text = f"Diese IBAN gehört bereits zum Konto „{row[0].name}“."
        return bad_request(text, {"iban": "Bereits vorhanden"}, code="iban_taken")
    return bad_request(
        "Das Konto kann mit dieser IBAN nicht gespeichert werden. Bitte wenden Sie sich an eine Person, die alle "
        "Konten verwaltet.",
        {"iban": "Nicht möglich"},
        code="iban_unavailable",
    )


def flush(db: Session, principal: Principal, iban: str | None) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if iban and "uq_accounts_iban" in str(exc.orig):
            raise _iban_taken(db, principal, iban) from None
        raise


def create_account(db: Session, principal: Principal, data: AccountIn) -> AccountOut:
    account = Account(**data.model_dump(), currency="EUR", created_by=principal.user.id)
    # Die anlegende Person behält ihr Konto auch dann, wenn sie später nicht mehr alle Konten sieht (B-R-04).
    account.access.append(AccountAccess(user_id=principal.user.id, level="manage", granted_by=principal.user.id))
    db.add(account)
    flush(db, principal, data.iban)
    audit.record(
        db, "account.created", principal.actor, object_type="account", object_id=account.id, details={"type": data.type}
    )
    db.commit()
    return get_account(db, principal, account.id)


def get_account(db: Session, principal: Principal, account_id: uuid.UUID) -> AccountOut:
    account, level = account_or_404(db, principal, account_id)
    return to_out(
        account, level, _booked(db, [account.id]).get(account.id), _reported(db, [account.id]).get(account.id)
    )


def _managed(db: Session, principal: Principal, account_id: uuid.UUID, version: int) -> Account:
    account, _ = account_or_404(db, principal, account_id, "manage")
    if account.version != version:
        raise conflict(extra={"current_version": account.version})
    return account


def update_account(
    db: Session, principal: Principal, account_id: uuid.UUID, version: int, data: AccountIn
) -> AccountOut:
    account = _managed(db, principal, account_id, version)
    changed = [f for f in _FIELDS if getattr(account, f) != getattr(data, f)]
    for f in changed:
        setattr(account, f, getattr(data, f))
    if changed:
        if {"opening_balance", "opening_date"} & set(changed):
            # Selbst festgelegt: Der erste Bankabruf leitet ihn nicht mehr ab
            db.execute(
                update(ConnectionAccount).where(ConnectionAccount.account_id == account.id).values(derive_opening=False)
            )
        flush(db, principal, data.iban)
        # Nur die Namen der geänderten Angaben: Das Protokoll liest auch die Systemadministration (TA-A04).
        audit.record(
            db,
            "account.updated",
            principal.actor,
            object_type="account",
            object_id=account.id,
            details={"changed": sorted(changed)},
        )
        db.commit()
    return get_account(db, principal, account_id)


def set_archived(db: Session, principal: Principal, account_id: uuid.UUID, version: int, archived: bool) -> AccountOut:
    account = _managed(db, principal, account_id, version)
    if (account.archived_at is not None) != archived:
        account.archived_at = utcnow() if archived else None
        db.flush()
        action = "account.archived" if archived else "account.restored"
        audit.record(db, action, principal.actor, object_type="account", object_id=account.id)
        db.commit()
    return get_account(db, principal, account_id)


def delete_account(db: Session, principal: Principal, account_id: uuid.UUID, version: int) -> None:
    """Endgültig löschen, nur aus dem Archiv: Der Zwischenschritt schützt vor versehentlichem Datenverlust."""
    account = _managed(db, principal, account_id, version)
    if account.archived_at is None:
        raise bad_request("Bitte archivieren Sie das Konto zuerst. Danach kann es endgültig gelöscht werden.")
    audit.record(db, "account.deleted", principal.actor, object_type="account", object_id=account.id)
    file_ids = list(db.scalars(select(StatementImport.id).where(StatementImport.account_id == account.id)))
    receipts = files.receipt_ids(db, Transaction.account_id == account.id)
    # Ohne Gegenkonto würde aus einer Umbuchung eine Ausgabe: Die Vorlage ruht, bis jemand sie prüft (B-I-33)
    db.execute(update(BookingTemplate).where(BookingTemplate.counter_account_id == account.id).values(is_active=False))
    db.delete(account)
    db.flush()
    transfers.cleanup(db)
    db.commit()
    for file_id in file_ids:
        files.remove(file_id)
    files.remove_receipts(receipts)


# --------------------------------------------------------------------------- Freigaben


def _person(user: User, permissions: frozenset[str], principal: Principal) -> PersonOut:
    return PersonOut(
        id=user.id,
        name=user.display_name,
        all_accounts=sees_all(permissions),
        max_level=max_level(permissions),
        active=user.is_active,
        is_self=user.id == principal.user.id,
    )


def household_access(db: Session, principal: Principal) -> HouseholdAccess:
    """Personen und Freigaben, beschränkt auf Konten, die die anfragende Person verwaltet."""
    managed = [
        a
        for a, level in db.execute(
            visible_accounts(principal).order_by(Account.group_name.nulls_last(), func.lower(Account.name), Account.id)
        ).tuples()
        if level == "manage"
    ]
    ids = [a.id for a in managed]
    grants = list(db.execute(select(AccountAccess).where(AccountAccess.account_id.in_(ids))).scalars())
    granted_users = {g.user_id for g in grants}
    persons = []
    for user in db.execute(
        select(User)
        .where(or_(User.is_active.is_(True), User.id.in_(granted_users)))
        .order_by(func.lower(User.first_name), func.lower(User.last_name), User.id)
    ).scalars():
        permissions = load_principal(db, user).permissions
        # Reine Systemkonten ohne Kontenrechte erscheinen nicht (TA-A04)
        if "accounts.read" in permissions or user.id in granted_users:
            persons.append(_person(user, permissions, principal))
    return HouseholdAccess(
        persons=persons,
        accounts=[
            SharedAccount(id=a.id, name=a.name, group_name=a.group_name, archived=a.archived_at is not None)
            for a in managed
        ],
        grants=[GrantCell.model_validate(g, from_attributes=True) for g in grants],
    )


def set_access(db: Session, principal: Principal, account_id: uuid.UUID, user_id: uuid.UUID, level: str | None) -> None:
    """Freigabe setzen, ändern oder entziehen. Wirkt ab der nächsten Anfrage der Person (B-R-07)."""
    account, _ = account_or_404(db, principal, account_id, "manage")
    if user_id == principal.user.id:
        raise forbidden("Ihre eigene Freigabe können Sie nicht ändern.")
    user = db.get(User, user_id)
    current = db.get(AccountAccess, (account.id, user_id), with_for_update=True)
    if user is None:
        raise not_found("Person nicht gefunden.")
    if level is not None:
        cap = max_level(load_principal(db, user).permissions)
        if cap is None:
            raise bad_request("Diese Person hat keine Rolle, mit der sie Konten sehen darf.")
        if RANK[level] > RANK[cap]:
            raise bad_request(f"Die Rolle dieser Person erlaubt höchstens die Stufe „{LEVEL_NAMES[cap]}“.")
    old = current.level if current else None
    if old == level:
        return
    if level is None:
        db.delete(current)
    elif current is None:
        db.add(AccountAccess(account_id=account.id, user_id=user_id, level=level, granted_by=principal.user.id))
    else:
        current.level, current.granted_by = level, principal.user.id
    db.flush()
    audit.record(
        db,
        "account.access.changed" if level else "account.access.revoked",
        principal.actor,
        object_type="account",
        object_id=account.id,
        details={"user_id": str(user_id), "old": old, "new": level},
    )
    db.commit()


def view_as(db: Session, principal: Principal, user_id: uuid.UUID) -> AccountList:
    """„Was sieht …?“ (B-R-08): dieselbe Abfrage wie in der Sitzung der Person, ohne sich als sie anzumelden.

    Nur für Personen, die ohnehin alle Konten sehen – sonst verriete die Ansicht fremde Konten (B-R-06).
    """
    if not sees_all(principal.permissions):
        raise forbidden()
    user = db.get(User, user_id)
    if user is None:
        raise not_found("Person nicht gefunden.")
    return list_accounts(db, load_principal(db, user))
