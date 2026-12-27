"""Budgets und persönliche Hinweise je Konto (B-A-06, B-A-07, B-N-02)."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import uuid_pk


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
