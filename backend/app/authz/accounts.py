"""Zugriff auf Konten (TA-R03, B-R-02…06) – einzige Stelle, die über die Sichtbarkeit von Konten entscheidet.

Die wirksame Stufe ergibt sich bei jeder Anfrage neu aus den Rechten der Person und ihrer Freigabe:

- ``accounts.all`` → Verwalten für jedes Konto, auch künftige,
- sonst die Freigabe je Konto; ohne ``accounts.write`` höchstens Sehen,
- ohne ``accounts.read`` kein Zugriff, auch wenn noch eine Freigabe gespeichert ist.

Ein nicht freigegebenes Konto ist für die Person nicht vorhanden: 404 statt 403, damit sich sein
Vorhandensein nicht erraten lässt. Jede Abfrage, die Konten oder später Umsätze liefert, beginnt mit
``visible_accounts``.
"""

import uuid
from typing import Literal

from sqlalchemy import Select, String, and_, literal, select, true
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import forbidden, not_found
from app.models import Account, AccountAccess

Level = Literal["view", "edit", "manage"]
RANK: dict[str, int] = {"view": 1, "edit": 2, "manage": 3}
LEVEL_NAMES: dict[str, str] = {"view": "Sehen", "edit": "Bearbeiten", "manage": "Verwalten"}


def max_level(permissions: frozenset[str]) -> Level | None:
    """Höchste Stufe, die die Rollen einer Person für eine einzelne Freigabe zulassen."""
    if "accounts.read" not in permissions:
        return None
    return "manage" if "accounts.write" in permissions else "view"


def sees_all(permissions: frozenset[str]) -> bool:
    return "accounts.all" in permissions and "accounts.read" in permissions


def visible_accounts(principal: Principal) -> Select[Account, str]:
    """Abfrage (Konto, wirksame Stufe) über alle Konten, die die Person sehen darf."""
    perms = principal.permissions
    if sees_all(perms):
        return select(Account, literal("manage", String))
    cap = max_level(perms)
    level = literal("view", String) if cap == "view" else AccountAccess.level
    stmt = select(Account, level).join(
        AccountAccess, and_(AccountAccess.account_id == Account.id, AccountAccess.user_id == principal.user.id)
    )
    return stmt if cap else stmt.where(~true())


def account_or_404(
    db: Session, principal: Principal, account_id: uuid.UUID, minimum: Level = "view"
) -> tuple[Account, str]:
    row = db.execute(visible_accounts(principal).where(Account.id == account_id)).one_or_none()
    if row is None:
        raise not_found()
    account, level = row
    if RANK[level] < RANK[minimum]:
        raise forbidden(f"Dafür benötigen Sie für dieses Konto die Stufe „{LEVEL_NAMES[minimum]}“.")
    return account, level
