"""Hintergrundverarbeitung (Celery mit Redis als Broker).

Grundausstattung: LDAP-Nachprüfung aktiver Sitzungen, Bereinigung abgelaufener Sitzungen und
Anmeldeversuche, E-Mail-Versand (Outbox), Update-Mitteilung je Version, Löschen gelesener
Benachrichtigungen nach der eingestellten Frist (TA-BN03). Dazu die Bankabrufe (B-F-05, B-F-06) in eigener
Warteschlange, die einstellbaren Hinweise (B-N-02), überwachte Importordner und wiederkehrende Buchungen.
"""

from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_ready

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("banking", broker=settings.redis_dsn, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,
    task_ignore_result=True,
    timezone="Europe/Berlin",
    enable_utc=True,
    worker_hijack_root_logger=False,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    # Bankabrufe warten auf Eingaben der Person; eigener Dienst, damit sie nichts anderes aufhalten
    task_routes={"banking.bank_sync": {"queue": "bank"}},
    beat_schedule={
        "bank-supervise": {"task": "banking.bank_supervise", "schedule": 30.0},
        # B-N-02: Kontostand, hohe Abbuchung, Budget, überfälliger Auszug
        "alerts": {"task": "banking.alerts", "schedule": 300.0},
        # B-I-06: überwachte Importordner; B-I-33: wiederkehrende Buchungen
        "inbox": {"task": "banking.inbox", "schedule": 60.0},
        "templates": {"task": "banking.templates", "schedule": 600.0},
        "files-sweep": {"task": "banking.files_sweep", "schedule": crontab(hour=3, minute=41)},
        "ldap-revalidate": {"task": "banking.ldap_revalidate", "schedule": 60.0},
        "sessions-cleanup": {"task": "banking.sessions_cleanup", "schedule": 15 * 60.0},
        "login-attempts-cleanup": {"task": "banking.login_attempts_cleanup", "schedule": 6 * 3600.0},
        # NF-04: erster Versandversuch binnen 60 Sekunden, auch wenn der Sofortanstoß verloren geht
        "mail-dispatch": {"task": "banking.mail_dispatch", "schedule": 15.0},
        # Update-Mitteilung bei neuer Version (einmal je Version; wartet, bis SMTP aktiv ist)
        "release-notify": {"task": "banking.release_notify", "schedule": 300.0},
        # TA-BN03: gelesene Benachrichtigungen nach Frist löschen
        "notifications-cleanup": {"task": "banking.notifications_cleanup", "schedule": crontab(hour=2, minute=17)},
    },
)


@worker_ready.connect
def _announce_release(**_: object) -> None:
    """Nach dem Start (z. B. nach einem Update) die Update-Mitteilung sofort prüfen statt erst nach 5 Minuten."""
    celery_app.send_task("banking.release_notify")
