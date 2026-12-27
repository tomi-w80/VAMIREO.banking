"""Budgets, Vorlagen und persönliche Hinweise je Konto (B-A-06, B-A-07, B-I-33, B-N-02)."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, false, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, uuid_pk


class Budget(Base):
    """Monatliches Budget einer Kategorie ab einem Monat; frühere Monate behalten ihren Betrag.

    Ohne ``user_id`` gilt es für den Haushalt und damit für alle, die alle Konten sehen. Sonst gehört es einer Person
    und zählt nur deren Konten. ``amount`` leer: ab diesem Monat kein Budget mehr.
    """

    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("extract(day FROM month) = 1", name="month"),
        Index(
            "uq_budgets_month",
            text("coalesce(user_id, '00000000-0000-0000-0000-000000000000')"),
            "category_id",
            "month",
            unique=True,
        ),
        Index("ix_budgets_category_id", "category_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))


#: Abstand wiederkehrender Buchungen in Monaten; 0: nach Wochen, siehe app/domain/schedule.py
TEMPLATE_INTERVALS = ("weekly", "biweekly", "monthly", "quarterly", "halfyearly", "yearly")


class BookingTemplate(Base):
    """Vorlage einer wiederkehrenden manuellen Buchung (B-I-33)."""

    __tablename__ = "booking_templates"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="amount"),
        CheckConstraint(check_in("interval", TEMPLATE_INTERVALS), name="interval"),
        CheckConstraint("counter_account_id <> account_id", name="counter"),
        CheckConstraint("cardinality(tags) <= 10", name="tags"),
        Index("ix_booking_templates_account_id", "account_id"),
        Index("ix_booking_templates_next_date", "next_date"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    counterparty_name: Mapped[str | None] = mapped_column(String(140))
    purpose: Mapped[str | None] = mapped_column(String(500))
    note: Mapped[str | None] = mapped_column(String(500))
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, default=list, server_default="{}")
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    # Umbuchung: Die Gegenbuchung auf diesem Konto entsteht mit. Wird es gelöscht, ruht die Vorlage.
    counter_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"))
    interval: Mapped[str] = mapped_column(String(10), nullable=False)
    # Alle Termine zählen ab dem ersten; so bleibt der 31. auch nach dem Februar der 31.
    first_date: Mapped[date] = mapped_column(Date, nullable=False)
    # Leer: alle Termine sind gebucht
    next_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    # Ohne Zutun buchen; sonst erscheint der Termin als fällig
    automatic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Mit den Rechten dieser Person wird gebucht; sie erhält auch die Hinweise
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class AccountAlert(Base):
    """Hinweise einer Person zu einem Konto: Kontostand unter einem Wert, Auszug überfällig (B-N-02, B-I-07)."""

    __tablename__ = "account_alerts"
    __table_args__ = (
        CheckConstraint("statement_days BETWEEN 1 AND 400", name="statement_days"),
        CheckConstraint("balance_below IS NOT NULL OR statement_days IS NOT NULL", name="any"),
        Index("ix_account_alerts_account_id", "account_id"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    balance_below: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    statement_days: Mapped[int | None] = mapped_column(Integer)
    # Bereits gemeldet; erst wenn der Kontostand den Wert wieder erreicht, wird erneut gemeldet
    balance_reported: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class HiddenRecurring(Base):
    """Von einer Person ausgeblendete wiederkehrende Zahlung (B-A-07)."""

    __tablename__ = "hidden_recurring"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
