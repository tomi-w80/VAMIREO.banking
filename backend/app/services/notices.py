"""Hinweise: Glocke immer, E-Mail nur auf Wunsch je Art (B-N-01, B-N-02, TA-K04, TA-M08).

Weder Hinweis noch E-Mail nennen Kontonamen, IBAN oder Beträge.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, NotificationPreference, User
from app.services import notifications, outbox, smtp
from app.services.settings import get_system_settings

LINK = "/bankzugaenge"
#: Art → (Bezeichnung in den Einstellungen, Text)
TYPES: dict[str, tuple[str, str]] = {
    "bank_approval": (
        "Freigabe bei der Bank nötig",
        "Die Bank verlangt eine Freigabe. Der automatische Abruf ruht, bis Sie selbst abrufen.",
    ),
    "bank_failed": (
        "Automatischer Abruf fehlgeschlagen",
        "Ein automatischer Abruf ist fehlgeschlagen. Unter „Kontenabruf“ steht der Grund.",
    ),
    "bank_account_new": (
        "Bank meldet ein neues Konto",
        "Die Bank meldet ein neues Konto. Bitte legen Sie fest, ob es verwendet werden soll.",
    ),
    "bank_account_missing": (
        "Bank meldet ein Konto nicht mehr",
        "Ein verbundenes Konto wird von der Bank nicht mehr gemeldet. Ihre Daten bleiben erhalten.",
    ),
    "bank_balance": (
        "Saldo weicht ab",
        "Bei einem Konto weicht der berechnete Saldo vom Saldo der Bank ab. Bitte prüfen Sie die Buchungen.",
    ),
    "balance_low": (
        "Kontostand unter Ihrem Wert",
        "Der Stand eines Kontos liegt unter dem Wert, den Sie festgelegt haben.",
    ),
    "large_debit": (
        "Hohe Abbuchung",
        "Auf einem Konto gibt es eine Abbuchung über Ihrem Wert. Bitte prüfen Sie den Umsatz.",
    ),
    "budget_exceeded": ("Budget überschritten", "Ein Budget ist in diesem Monat überschritten."),
    "statement_overdue": (
        "Auszug überfällig",
        "Für ein Konto fehlt der erwartete Kontoauszug. Bitte importieren Sie die Datei.",
    ),
    "import_review": (
        "Importdatei zu prüfen",
        "Eine Datei aus einem überwachten Ordner ist eingelesen und wartet auf Ihre Prüfung.",
    ),
    "import_failed": (
        "Importdatei nicht lesbar",
        "Eine Datei aus einem überwachten Ordner konnte nicht eingelesen werden. Der Grund steht beim Konto.",
    ),
    "template_due": ("Buchung fällig", "Eine wiederkehrende Buchung ist fällig. Bitte buchen Sie sie."),
    "template_failed": (
        "Wiederkehrende Buchung nicht möglich",
        "Eine wiederkehrende Buchung konnte nicht angelegt werden. Bitte prüfen Sie die Vorlage.",
    ),
}
#: Einstellbare Hinweise (B-N-02)
OPTIONAL = ("balance_low", "large_debit", "budget_exceeded", "statement_overdue")


def concerns(type: str, permissions: frozenset[str]) -> bool:
    """Kann diese Art die Person betreffen?"""
    if type.startswith("bank_"):
        return "connections.manage" in permissions
    return ("accounts.read" if type in OPTIONAL else "accounts.write") in permissions


def send(db: Session, user_id: uuid.UUID, type: str, key: str, link: str = LINK) -> None:
    """Hinweis in die laufende Transaktion stellen. Derselbe Schlüssel meldet nur einmal."""
    title, text = TYPES[type]
    dedup = f"{type}:{key}"
    exists = select(Notification.id).where(Notification.user_id == user_id, Notification.dedup_key == dedup)
    if db.scalar(exists):
        return
    notifications.notify(db, [user_id], type=type, text=text, dedup_key=dedup, link=link)
    wanted = db.get(NotificationPreference, (user_id, type))
    user = db.get(User, user_id)
    if not (wanted and wanted.email and user and user.is_active and user.email and smtp.get_config(db).enabled):
        return
    base = get_system_settings(db).app_base_url
    outbox.queue_mail(
        db,
        "benachrichtigung",
        user.email,
        {
            "vorname": user.first_name,
            "nachname": user.last_name,
            "betreff": title,
            "hinweis": text,
            "link": f"{base}/app{link}" if base else "VAMIREO.banking",
        },
        idempotency_key=f"notice:{user_id}:{dedup}",
        recipient_user_id=user_id,
    )
