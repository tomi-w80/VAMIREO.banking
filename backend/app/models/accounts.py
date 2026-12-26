"""Konten und Kontenfreigaben (B-K-01…07, B-R-02)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

ACCOUNT_TYPES = (
    "girokonto",
    "tagesgeld",
    "festgeld",
    "kreditkarte",
    "darlehen",
    "bausparen",
    "bargeld",
    "sonstiges",
)
ACCOUNT_COLORS = ("blau", "tuerkis", "gruen", "gelb", "orange", "rot", "violett", "grau")
#: Stufen der Freigabe, aufsteigend; jede schließt die vorherigen ein (B-R-02).
ACCESS_LEVELS = ("view", "edit", "manage")


class Account(Base):
    """Konto des Haushalts. Die Währung ist in Version 1.0 immer EUR (B-K-03)."""

    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(check_in("type", ACCOUNT_TYPES), name="type"),
        CheckConstraint(check_in("color", ACCOUNT_COLORS), name="color"),
        CheckConstraint("currency = 'EUR'", name="currency"),
        CheckConstraint(
            "card_last4 IS NULL OR (card_last4 ~ '^[0-9]{4}$' AND type = 'kreditkarte')", name="card_last4"
        ),
        CheckConstraint("iban IS NULL OR iban ~ '^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$'", name="iban"),
        # Dasselbe Konto gibt es im Haushalt nur einmal, auch archiviert (B-K-05)
        Index("uq_accounts_iban", "iban", unique=True, postgresql_where=text("iban IS NOT NULL")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    bank_name: Mapped[str | None] = mapped_column(String(100))
    holder: Mapped[str | None] = mapped_column(String(100))
    iban: Mapped[str | None] = mapped_column(String(34))
    card_last4: Mapped[str | None] = mapped_column(String(4))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    opening_date: Mapped[date] = mapped_column(Date, nullable=False)
    group_name: Mapped[str | None] = mapped_column(String(60))
    color: Mapped[str] = mapped_column(String(20), nullable=False, default="blau")
    include_in_total: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Konto der Simulationsbank: überall gekennzeichnet, zählt nie zum Gesamtsaldo (B-F-15)
    simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    access: Mapped[list["AccountAccess"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    __mapper_args__ = {"version_id_col": version}


class AccountAccess(Base):
    """Freigabe eines Kontos für eine Person. Fehlt die Zeile, ist das Konto für sie nicht vorhanden (B-R-06)."""

    __tablename__ = "account_access"
    __table_args__ = (
        CheckConstraint(check_in("level", ACCESS_LEVELS), name="level"),
        Index("ix_account_access_user_id", "user_id"),
    )
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
