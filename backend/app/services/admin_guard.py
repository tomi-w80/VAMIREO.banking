"""Schutz des letzten lokalen Administrators (TA-P01) und der letzten Person mit „Alle Konten“ (B-R-07)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.models import Role, User, UserRoleAssignment

ADMIN_CORE = frozenset({"system.users.manage", "system.roles.manage"})


def admin_capable_local_users(
    db: Session,
    *,
    exclude_user: uuid.UUID | None = None,
    exclude_assignment: uuid.UUID | None = None,
    role_override: tuple[uuid.UUID, set[str]] | None = None,
) -> set[uuid.UUID]:
    rows = db.execute(
        select(UserRoleAssignment, User)
        .join(User, User.id == UserRoleAssignment.user_id)
        .where(
            UserRoleAssignment.revoked_at.is_(None),
            UserRoleAssignment.valid_until.is_(None),
            User.account_type == "local",
            User.is_active.is_(True),
        )
    ).all()
    result: set[uuid.UUID] = set()
    for assignment, user in rows:
        if user.id == exclude_user or assignment.id == exclude_assignment:
            continue
        role: Role = assignment.role
        perms = role_override[1] if role_override and role_override[0] == role.id else role.permission_keys
        if ADMIN_CORE <= set(perms):
            result.add(user.id)
    return result


def ensure_admin_remains(db: Session, **kwargs) -> None:  # noqa: ANN003
    if not admin_capable_local_users(db, **kwargs):
        raise bad_request(
            "Diese Änderung ist nicht möglich: Es muss mindestens ein aktives lokales Administratorkonto "
            "(unbefristet) mit Benutzer- und Rollenverwaltung bestehen bleiben.",
            code="last_admin",
        )


ALL_ACCOUNTS = frozenset({"accounts.read", "accounts.all"})


def _all_account_holders(
    db: Session,
    *,
    exclude_user: uuid.UUID | None = None,
    exclude_assignment: uuid.UUID | None = None,
    role_override: tuple[uuid.UUID, set[str]] | None = None,
) -> set[uuid.UUID]:
    """Aktive Personen, die unbefristet alle Konten sehen (Rechte dürfen aus mehreren Rollen stammen)."""
    permissions: dict[uuid.UUID, set[str]] = {}
    for a in db.execute(
        select(UserRoleAssignment)
        .join(User, User.id == UserRoleAssignment.user_id)
        .where(
            UserRoleAssignment.revoked_at.is_(None),
            UserRoleAssignment.valid_until.is_(None),
            User.is_active.is_(True),
        )
    ).scalars():
        if a.user_id == exclude_user or a.id == exclude_assignment:
            continue
        granted = role_override[1] if role_override and role_override[0] == a.role_id else a.role.permission_keys
        permissions.setdefault(a.user_id, set()).update(granted)
    return {uid for uid, granted in permissions.items() if ALL_ACCOUNTS <= granted}


def ensure_all_accounts_remains(db: Session, **kwargs) -> None:  # noqa: ANN003
    """Vor der Änderung aufrufen. Greift erst, wenn es eine solche Person gibt (neue Installation: noch nicht)."""
    if _all_account_holders(db) and not _all_account_holders(db, **kwargs):
        raise bad_request(
            "Diese Änderung ist nicht möglich: Mindestens eine aktive Person muss unbefristet alle Konten sehen "
            "(Rolle Eltern).",
            code="last_all_accounts",
        )
