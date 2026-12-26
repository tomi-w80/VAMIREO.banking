"""Sofortanstoß von Hintergrundaufgaben nach einem Commit (z. B. E-Mail-Versand).

Der Anstoß läuft in einem eigenen Thread, damit die Anfrage nie auf den Broker wartet. Ist der
Broker nicht erreichbar, übernimmt der Zeitplan des Schedulers; der Vorgang selbst ist bereits
gespeichert.
"""

import logging
import threading
import uuid

log = logging.getLogger(__name__)

MAIL = "banking.mail_dispatch"
RELEASE = "banking.release_notify"
SYNC = "banking.bank_sync"


def _send(task_names: tuple[str, ...], args: tuple[str, ...] = ()) -> None:
    try:
        from app.workers.celery_app import celery_app

        with celery_app.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, timeout=2)
            for name in task_names:
                celery_app.send_task(name, args=args, connection=conn, retry=False)
    except Exception:  # noqa: BLE001
        log.warning("Hintergrundaufgabe konnte nicht sofort angestoßen werden; der Zeitplan übernimmt.")


def trigger(*task_names: str) -> None:
    threading.Thread(target=_send, args=(task_names,), name="task-trigger", daemon=True).start()


def trigger_sync(run_id: uuid.UUID) -> None:
    """Bankabruf anstoßen. Die Nachricht enthält nur seine ID, nie Zugangsdaten."""
    threading.Thread(target=_send, args=((SYNC,), (str(run_id),)), name="sync-trigger", daemon=True).start()
