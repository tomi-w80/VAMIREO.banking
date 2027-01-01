"""Nachbereitung einer Wiederherstellung (B-X-04).

Die Sicherung ist älter als die Wirklichkeit: Sitzungen können inzwischen beendet, E-Mails verschickt und Bank-PINs
geändert oder nach einer Fehlanmeldung gelöscht worden sein. Nichts davon darf von selbst weiterlaufen.
"""

from typing import Any, cast

from sqlalchemy import CursorResult, delete, update
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import BankConnection, EmailMessage, Passkey, SyncRun, UserSession
from app.models.banking import OPEN_RUNS
from app.services import audit


def settle(db: Session) -> dict[str, int]:
    """Vor dem Start der Dienste aufrufen; schreibt fest und nennt die Anzahlen."""

    def run(stmt: Any) -> int:
        return cast("CursorResult[Any]", db.execute(stmt)).rowcount or 0

    counts = {
        "sessions": run(
            update(UserSession)
            .where(UserSession.state.in_(("active", "suspended")))
            .values(state="revoked", revoke_reason="restored")
        ),
        # Ein inzwischen entferntes, etwa verlorenes Gerät darf nicht wieder hineinkommen
        "passkeys": run(delete(Passkey)),
        # Der Zeitplan ruht bis zum nächsten eigenen Abruf, wie nach einer verlangten Freigabe (B-F-06)
        "schedules": run(
            update(BankConnection)
            .where(BankConnection.schedule != [], BankConnection.approval_needed.is_(False))
            .values(approval_needed=True)
        ),
        "runs": run(
            update(SyncRun)
            .where(SyncRun.status.in_(OPEN_RUNS))
            .values(status="failed", prompt=None, error="interrupted", finished_at=utcnow())
        ),
        "mails": run(
            update(EmailMessage)
            .where(EmailMessage.status.in_(("ausstehend", "wird_gesendet")))
            .values(status="abgebrochen")
        ),
    }
    audit.record(db, "system.restored", audit.SYSTEM, details=counts, system=True)
    db.commit()
    return counts
