"""Buchungen und Dateiimport (B-I-01 bis B-I-32)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk
from app.models.assignment import TransactionPart

IMPORT_FORMATS = ("csv", "xlsx", "camt.052", "camt.053", "camt.054", "mt940", "pdf")
#: preview = Vorschau, nichts gebucht; applied = übernommen; filed = PDF ohne Leseprofil, nur abgelegt (B-I-24)
IMPORT_STATUS = ("preview", "applied", "filed")
RECEIPT_TYPES = ("application/pdf", "image/jpeg", "image/png", "image/webp")
ROW_ACTIONS = ("new", "match", "duplicate", "possible_duplicate", "pending", "outside", "error")


class Transaction(Base):
    """Umsatz eines Kontos. Der Saldo ist immer Anfangssaldo plus Summe der Buchungen."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="amount"),
        # Importierte Umsätze gehören genau zu einer Datei, manuelle und abgerufene zu keiner (B-I-04)
        CheckConstraint(
            "(source IN ('manual', 'bank') AND import_id IS NULL) OR (source = 'import' AND import_id IS NOT NULL)",
            name="source",
        ),
        # Vorgemerkt meldet nur die Bank (B-F-12)
        CheckConstraint("source = 'bank' OR NOT pending", name="pending"),
        CheckConstraint("card_last4 IS NULL OR card_last4 ~ '^[0-9]{4}$'", name="card_last4"),
        CheckConstraint("cardinality(tags) <= 10", name="tags"),
        Index("ix_transactions_account_date", "account_id", "booking_date"),
        Index("ix_transactions_import_id", "import_id"),
        Index("ix_transactions_tags", "tags", postgresql_using="gin"),
        Index(
            "uq_transactions_reference",
            "account_id",
            "bank_reference",
            unique=True,
            postgresql_where=text("bank_reference IS NOT NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    import_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("statement_imports.id"))
    # Von der Bank angekündigt, aber noch nicht gebucht: zählt nicht zum Saldo
    pending: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    # Originaldaten: bei importierten und abgerufenen Umsätzen unveränderlich (B-I-32)
    booking_date: Mapped[date] = mapped_column(Date, nullable=False)
    value_date: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    counterparty_name: Mapped[str | None] = mapped_column(String(140))
    counterparty_iban: Mapped[str | None] = mapped_column(String(34))
    counterparty_bic: Mapped[str | None] = mapped_column(String(11))
    purpose: Mapped[str | None] = mapped_column(String(500))
    booking_text: Mapped[str | None] = mapped_column(String(140))
    bank_reference: Mapped[str | None] = mapped_column(String(140))
    end_to_end_id: Mapped[str | None] = mapped_column(String(140))
    mandate_reference: Mapped[str | None] = mapped_column(String(140))
    creditor_id: Mapped[str | None] = mapped_column(String(35))
    original_amount: Mapped[str | None] = mapped_column(String(40))
    card_last4: Mapped[str | None] = mapped_column(String(4))
    # Eigene Angaben, immer änderbar
    display_name: Mapped[str | None] = mapped_column(String(140))
    note: Mapped[str | None] = mapped_column(String(500))
    # Schlagwörter stehen an der Buchung selbst; so verrät keine gemeinsame Liste fremde Konten (B-C-09, B-R-06)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, default=list, server_default="{}")
    # Differenz aus einem Kassensturz (B-I-34)
    adjustment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    # In der Importvorschau berichtigt: Feld → in der Datei gelesener Wert (B-I-22)
    corrected: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Angaben der manuellen Buchung vor dem Zusammenführen; Grundlage für die Rücknahme des Imports (B-I-31, B-I-05)
    manual_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    parts: Mapped[list[TransactionPart]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by=TransactionPart.position
    )
    receipts: Mapped[list["Receipt"]] = relationship(passive_deletes="all", order_by="Receipt.id")
    __mapper_args__ = {"version_id_col": version}

    def __init__(self, **values: Any) -> None:
        super().__init__(**values)
        if not self.parts:
            # Jede Buchung hat mindestens einen Teilbetrag (B-C-04)
            self.parts = [TransactionPart(position=1, amount=self.amount)]


class Receipt(Base):
    """Beleg zu einer Buchung. Die Datei liegt verschlüsselt in der Dokumentablage (B-C-10)."""

    __tablename__ = "receipts"
    __table_args__ = (
        CheckConstraint(check_in("mime", RECEIPT_TYPES), name="mime"),
        Index("ix_receipts_transaction_id", "transaction_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    transaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(40), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class StatementImport(Base):
    """Importierte Datei mit Vorschau. Das Original liegt verschlüsselt in der Dokumentablage (B-I-04)."""

    __tablename__ = "statement_imports"
    __table_args__ = (
        CheckConstraint(check_in("format", IMPORT_FORMATS), name="format"),
        CheckConstraint(check_in("status", IMPORT_STATUS), name="status"),
        CheckConstraint("status <> 'filed' OR format = 'pdf'", name="filed_only_pdf"),
        Index("ix_statement_imports_account_id", "account_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    format: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    applied_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class StatementImportRow(Base):
    """Gelesener Umsatz der Vorschau mit Prüfergebnis und Entscheidung der Person."""

    __tablename__ = "statement_import_rows"
    __table_args__ = (
        CheckConstraint(check_in("action", ROW_ACTIONS), name="action"),
        CheckConstraint("decision IN ('import', 'merge', 'skip')", name="decision"),
        CheckConstraint("decision <> 'merge' OR action = 'match'", name="merge"),
        CheckConstraint(
            "decision = 'skip' OR action IN ('new', 'match', 'possible_duplicate')", name="decision_allowed"
        ),
        Index("uq_statement_import_rows_position", "import_id", "position", unique=True),
        Index("ix_statement_import_rows_match_id", "match_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    import_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statement_imports.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    values: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    messages: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    decision: Mapped[str] = mapped_column(String(10), nullable=False)
    # Bereits erfasste Buchung, zu der dieser Umsatz passt
    match_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"))
    # Von Hand berichtigt: gelesene Werte der geänderten Felder und die Lesefehler der Zeile (B-I-22)
    original: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class ImportProfile(Base):
    """Zuletzt bestätigte Spaltenzuordnung je Konto und Dateiart (B-I-11)."""

    __tablename__ = "import_profiles"
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    format: Mapped[str] = mapped_column(String(10), primary_key=True)
    mapping: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = updated_at()


class AccountInbox(Base):
    """Überwachter Ordner auf dem Server für ein Konto (B-I-06)."""

    __tablename__ = "account_inboxes"
    __table_args__ = (
        CheckConstraint("folder ~ '^[a-z0-9][a-z0-9_-]{0,59}$'", name="folder"),
        Index("uq_account_inboxes_folder", "folder", unique=True),
    )
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)
    folder: Mapped[str] = mapped_column(String(60), nullable=False)
    # Ohne Rückfrage übernehmen, wenn alles lesbar ist und der Saldo stimmt
    automatic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Mit den Rechten dieser Person wird eingelesen; sie erhält auch die Hinweise
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_file_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(300))
