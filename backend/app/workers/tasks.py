import logging
import uuid
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, Result, delete, or_, update

from app.core.time import utcnow
from app.db.session import get_sessionmaker
from app.models import LoginAttempt, UserSession
from app.services.ldap_sessions import revalidate_due_sessions
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

LOGIN_ATTEMPT_RETENTION = timedelta(days=30)  # docs/DATENMODELL.md
ENDED_SESSION_RETENTION = timedelta(days=7)


def _rowcount(result: Result[Any]) -> int:
    return cast("CursorResult[Any]", result).rowcount or 0


@celery_app.task(name="banking.ldap_revalidate")
def ldap_revalidate() -> dict[str, int]:
    with get_sessionmaker()() as db:
        counts = revalidate_due_sessions(db)
    if counts["revoked"] or counts["unavailable"]:
        log.info("LDAP-Nachprüfung", extra={"counts": counts})
    return counts


@celery_app.task(name="banking.sessions_cleanup")
def sessions_cleanup() -> int:
    now = utcnow()
    with get_sessionmaker()() as db:
        db.execute(
            update(UserSession)
            .where(
                UserSession.state.in_(("active", "suspended")),
                or_(UserSession.idle_expires_at < now, UserSession.absolute_expires_at < now),
            )
            .values(state="expired")
        )
        removed = _rowcount(
            db.execute(
                delete(UserSession).where(
                    UserSession.state.in_(("expired", "revoked")),
                    UserSession.absolute_expires_at < now - ENDED_SESSION_RETENTION,
                )
            )
        )
        db.commit()
    return removed


@celery_app.task(name="banking.login_attempts_cleanup")
def login_attempts_cleanup() -> int:
    with get_sessionmaker()() as db:
        removed = _rowcount(
            db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < utcnow() - LOGIN_ATTEMPT_RETENTION))
        )
        db.commit()
    return removed


@celery_app.task(name="banking.mail_dispatch")
def mail_dispatch() -> dict[str, int]:
    from app.services.outbox import dispatch_due

    with get_sessionmaker()() as db:
        counts = dispatch_due(db)
    if counts["retry"] or counts["failed"]:
        log.warning("E-Mail-Versand mit Fehlern", extra={"counts": counts})
    return counts


@celery_app.task(name="banking.release_notify")
def release_notify() -> dict[str, object]:
    """Update-Mitteilung an alle Mitarbeitenden, einmal je Version (idempotent)."""
    from app.services import release_notes

    with get_sessionmaker()() as db:
        return release_notes.notify(db)


@celery_app.task(name="banking.notifications_cleanup")
def notifications_cleanup() -> int:
    """Gelesene Benachrichtigungen nach der eingestellten Frist löschen (TA-BN03)."""
    from app.models import Notification
    from app.services.settings import get_system_settings

    with get_sessionmaker()() as db:
        days = get_system_settings(db).notification_retention_days
        removed = _rowcount(
            db.execute(
                delete(Notification).where(
                    Notification.read_at.is_not(None), Notification.read_at < utcnow() - timedelta(days=days)
                )
            )
        )
        db.commit()
    return removed


@celery_app.task(name="banking.bank_sync")
def bank_sync(run_id: str) -> str | None:
    """Einen Bankabruf durchführen; läuft nur im Dienst ``bank`` (B-F-05)."""
    from app.services.bank_sync import execute

    return execute(uuid.UUID(run_id))


@celery_app.task(name="banking.bank_supervise")
def bank_supervise() -> dict[str, int]:
    from app.services.bank_sync import supervise

    with get_sessionmaker()() as db:
        return supervise(db)


@celery_app.task(name="banking.alerts")
def alerts() -> int:
    """Einstellbare Hinweise prüfen (B-N-02)."""
    from app.services.alerts import check_all

    with get_sessionmaker()() as db:
        return check_all(db)


@celery_app.task(name="banking.inbox")
def inbox() -> dict[str, int]:
    """Überwachte Importordner einlesen (B-I-06)."""
    from app.services.inbox import scan

    with get_sessionmaker()() as db:
        return scan(db)


@celery_app.task(name="banking.templates")
def templates() -> dict[str, int]:
    """Wiederkehrende Buchungen anlegen oder als fällig melden (B-I-33)."""
    from app.services.booking_templates import run_due

    with get_sessionmaker()() as db:
        return run_due(db)


@celery_app.task(name="banking.files_sweep")
def files_sweep() -> int:
    """Dateien ohne Eintrag in der Datenbank entfernen."""
    from app.services.files import sweep

    with get_sessionmaker()() as db:
        return sweep(db)
