"""Zuordnung von Buchungen: Kategorien, Regeln, Teilbeträge und Umbuchungen (B-U-01 bis B-U-09, B-C-01 bis B-C-08).

Jede Buchung hat mindestens einen Teilbetrag. Kategorie und Umbuchung hängen immer am Teilbetrag, nie an der Buchung;
Auswertungen zählen deshalb nur Teilbeträge (B-C-04). Dass deren Summe centgenau stimmt, sichert zusätzlich ein
Constraint-Trigger der Datenbank (Migration 0004).
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, uuid_pk
from app.models.accounts import ACCOUNT_COLORS

DIRECTIONS = ("in", "out", "both")
#: Symbole der Kategorien; gezeichnet werden sie in der Oberfläche (Icon.tsx)
CATEGORY_ICONS = (
    "home", "cart", "car", "heart", "book", "plane", "gift", "shield", "phone", "euro", "wallet", "coffee", "shirt",
    "child", "paw", "tool", "bolt", "ball", "stats", "organization", "tag",
)  # fmt: skip


class Category(Base):
    """Gemeinsame Kategorie des Haushalts, höchstens zwei Ebenen (B-C-02)."""

    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint(check_in("direction", DIRECTIONS), name="direction"),
        CheckConstraint(check_in("color", ACCOUNT_COLORS), name="color"),
        CheckConstraint("parent_id <> id", name="parent"),
        # Gleicher Name nur unter verschiedenen Hauptkategorien
        Index(
            "uq_categories_name",
            text("coalesce(parent_id, '00000000-0000-0000-0000-000000000000')"),
            text("lower(name)"),
            unique=True,
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    direction: Mapped[str] = mapped_column(String(4), nullable=False)
    color: Mapped[str] = mapped_column(String(20), nullable=False)
    icon: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class Rule(Base):
    """Regel zur automatischen Zuordnung. Es entscheidet die erste passende Regel (B-C-05)."""

    __tablename__ = "rules"
    __table_args__ = (
        CheckConstraint("direction IS NULL OR direction IN ('in', 'out')", name="direction"),
        CheckConstraint(
            "coalesce(counterparty, iban, creditor_id, text) IS NOT NULL OR amount_min IS NOT NULL "
            "OR amount_max IS NOT NULL OR account_id IS NOT NULL",
            name="condition",
        ),
        CheckConstraint(
            "category_id IS NOT NULL OR display_name IS NOT NULL OR transfer_account_id IS NOT NULL", name="result"
        ),
        CheckConstraint("NOT transfer_create OR transfer_account_id IS NOT NULL", name="transfer"),
        Index("ix_rules_position", "position"),
        Index("ix_rules_category_id", "category_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Bedingungen, alle angegebenen müssen zutreffen
    counterparty: Mapped[str | None] = mapped_column(String(300))
    iban: Mapped[str | None] = mapped_column(String(34))
    creditor_id: Mapped[str | None] = mapped_column(String(35))
    text: Mapped[str | None] = mapped_column(String(300))
    amount_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    amount_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    direction: Mapped[str | None] = mapped_column(String(3))
    # Ergebnis
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))
    display_name: Mapped[str | None] = mapped_column(String(140))
    transfer_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    transfer_create: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Die Regel wirkt nur auf Konten, die diese Person bearbeiten darf (B-C-08)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class Transfer(Base):
    """Umbuchung zwischen zwei eigenen Konten.

    Zwei Teilbeträge verweisen auf sie: verknüpft. Nur einer: „Gegenbuchung erwartet“ (B-U-03). Verschwindet eine
    Seite, etwa durch die Rücknahme eines Imports, wird die Gegenbuchung dadurch von selbst wieder erwartet.
    """

    __tablename__ = "transfers"
    __table_args__ = (
        CheckConstraint("out_account_id <> in_account_id", name="accounts"),
        CheckConstraint(check_in("source", ("auto", "manual", "rule")), name="source"),
        Index("ix_transfers_out_account_id", "out_account_id"),
        Index("ix_transfers_in_account_id", "in_account_id"),
        Index("ix_transfers_counter_transaction_id", "counter_transaction_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    out_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    in_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    # Von der Anwendung angelegte Gegenbuchung (B-U-04); sie verschwindet mit der Umbuchung wieder
    counter_transaction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class TransactionPart(Base):
    """Teilbetrag einer Buchung mit Kategorie, Notiz und Umbuchung (B-C-04, B-U-08)."""

    __tablename__ = "transaction_parts"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="amount"),
        CheckConstraint(
            "(category_id IS NULL) = (category_source IS NULL) AND category_source IN ('manual', 'rule')",
            name="category_source",
        ),
        Index("ix_transaction_parts_transaction_id", "transaction_id"),
        Index("ix_transaction_parts_category_id", "category_id"),
        Index("ix_transaction_parts_rule_id", "rule_id"),
        # Je Umbuchung höchstens ein Abgang und ein Zugang
        Index("uq_transaction_parts_transfer", "transfer_id", text("(amount > 0)"), unique=True),
        Index("ix_transaction_parts_open_amount", "amount", postgresql_where=text("transfer_id IS NULL")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    transaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))
    category_source: Mapped[str | None] = mapped_column(String(10))
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rules.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(500))
    transfer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transfers.id", ondelete="SET NULL"))


class TransferRejection(Base):
    """Abgelehnte oder aufgehobene Umbuchung, damit sie nicht erneut entsteht (B-U-02).

    Entweder das Paar zweier Buchungen oder, solange die Gegenbuchung fehlt, Buchung und Gegenkonto.
    """

    __tablename__ = "transfer_rejections"
    __table_args__ = (
        CheckConstraint("(other_transaction_id IS NULL) <> (account_id IS NULL)", name="target"),
        Index("ix_transfer_rejections_transaction_id", "transaction_id"),
        Index("ix_transfer_rejections_other_transaction_id", "other_transaction_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    transaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    other_transaction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
