"""Bankabruf: Banken, Zugänge, gemeldete Konten und Abrufe (B-F-01 bis B-F-15)."""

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
    LargeBinary,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

BANK_KINDS = ("fints", "simulation")
#: new = noch nie erfolgreich angemeldet; halted = angehalten, bis die Person selbst wieder abruft (B-F-08)
CONNECTION_STATUS = ("new", "active", "halted")
RUN_TRIGGERS = ("setup", "manual", "schedule")
OPEN_RUNS = ("queued", "running", "waiting")
#: approval = geplanter Abruf angehalten, weil die Bank eine Freigabe verlangt (B-F-06)
RUN_STATUS = (*OPEN_RUNS, "done", "partial", "failed", "approval", "cancelled", "expired")
RESULT_STATUS = ("ok", "failed", "skipped")


class Bank(Base):
    """Eintrag der Bankenliste. Verbindungen gibt es nur zu den hier hinterlegten Adressen (B-G-06)."""

    __tablename__ = "banks"
    __table_args__ = (
        CheckConstraint(check_in("kind", BANK_KINDS), name="kind"),
        CheckConstraint("blz ~ '^[0-9]{8}$'", name="blz"),
        CheckConstraint("kind = 'simulation' OR url ~ '^https://'", name="url"),
        UniqueConstraint("blz", name="uq_banks_blz"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="fints")
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    blz: Mapped[str] = mapped_column(String(8), nullable=False)
    bic: Mapped[str | None] = mapped_column(String(11))
    url: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    # So heißt die Kennung bei dieser Bank, z. B. „VR-NetKey oder Alias“
    login_label: Mapped[str] = mapped_column(String(60), nullable=False, default="Anmeldename")
    hint: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class BankConnection(Base):
    """Persönlicher Bankzugang. Kennung, PIN und Bankdaten der Bibliothek liegen nur verschlüsselt vor (B-F-09)."""

    __tablename__ = "bank_connections"
    __table_args__ = (
        CheckConstraint(check_in("status", CONNECTION_STATUS), name="status"),
        Index("ix_bank_connections_owner_id", "owner_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    bank_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("banks.id"), nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    login_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    customer_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    pin_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    # Systemkennung und Bankparameter; ohne sie verlangt die Bank bei jedem Abruf eine Freigabe
    state_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    tan_method: Mapped[str | None] = mapped_column(String(10))
    tan_method_name: Mapped[str | None] = mapped_column(String(60))
    tan_medium: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="new")
    halt_reason: Mapped[str | None] = mapped_column(String(30))
    # Die Bank verlangt eine Freigabe; bis zum nächsten eigenen Abruf ruht der Zeitplan (B-F-06)
    approval_needed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Uhrzeiten „HH:MM“ (Europe/Berlin)
    schedule: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    last_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bank: Mapped[Bank] = relationship()
    accounts: Mapped[list["ConnectionAccount"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ConnectionAccount.position"
    )
    __mapper_args__ = {"version_id_col": version}


class ConnectionAccount(Base):
    """Von der Bank an einem Zugang gemeldetes Konto und seine Verbindung zu einem Konto der Anwendung (B-F-02…04)."""

    __tablename__ = "connection_accounts"
    __table_args__ = (
        CheckConstraint("NOT (ignored AND account_id IS NOT NULL)", name="ignored"),
        UniqueConstraint("connection_id", "bank_key", name="uq_connection_accounts_key"),
        # Ein Konto wird nur über einen Zugang abgerufen (B-K-05)
        Index(
            "uq_connection_accounts_account_id",
            "account_id",
            unique=True,
            postgresql_where=text("account_id IS NOT NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    connection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bank_connections.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # IBAN oder „BLZ/Kontonummer/Unterkonto“
    bank_key: Mapped[str] = mapped_column(String(80), nullable=False)
    iban: Mapped[str | None] = mapped_column(String(34))
    product: Mapped[str | None] = mapped_column(String(60))
    holder: Mapped[str | None] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
    can_balance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    can_transactions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"))
    ignored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Neu angelegtes Konto: Der erste Abruf bestimmt den Anfangssaldo aus dem Saldo der Bank
    derive_opening: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Bis einschließlich dieses Tages sind die Umsätze abgerufen (B-F-11)
    synced_until: Mapped[date | None] = mapped_column(Date)
    # So viele Tage liefert die Bank höchstens zurück, soweit bekannt
    history_days: Mapped[int | None] = mapped_column(Integer)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    missing_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class SyncRun(Base):
    """Ein Abruf eines Zugangs. Je Zugang ist höchstens einer offen (B-F-07)."""

    __tablename__ = "sync_runs"
    __table_args__ = (
        CheckConstraint(check_in("trigger", RUN_TRIGGERS), name="trigger"),
        CheckConstraint(check_in("status", RUN_STATUS), name="status"),
        CheckConstraint("prompt IS NULL OR status = 'waiting'", name="prompt"),
        Index(
            "uq_sync_runs_open",
            "connection_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running', 'waiting')"),
        ),
        Index("ix_sync_runs_connection_id", "connection_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    connection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bank_connections.id", ondelete="CASCADE"), nullable=False
    )
    trigger: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="queued")
    # Offene Rückfrage an die Person (PIN, Verfahren, Freigabe, TAN); enthält nie die Antwort
    prompt: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    error: Mapped[str | None] = mapped_column(String(30))
    message: Mapped[str | None] = mapped_column(String(500))
    # Nur Rückmeldecodes der Bank, z. B. „9942“
    bank_codes: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # Nur dieses gemeldete Konto abrufen
    only_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("connection_accounts.id", ondelete="SET NULL"))
    started_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Lebenszeichen des Abrufdienstes; danach gilt der Abruf als abgebrochen
    lease_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    results: Mapped[list["SyncResult"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="SyncResult.id"
    )


class SyncResult(Base):
    """Ergebnis eines Abrufs für ein Konto (B-F-05)."""

    __tablename__ = "sync_results"
    __table_args__ = (
        CheckConstraint(check_in("status", RESULT_STATUS), name="status"),
        UniqueConstraint("run_id", "connection_account_id", name="uq_sync_results_account"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sync_runs.id", ondelete="CASCADE"), nullable=False)
    connection_account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("connection_accounts.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    error: Mapped[str | None] = mapped_column(String(30))
    messages: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    merged_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    known_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balance: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    balance_date: Mapped[date | None] = mapped_column(Date)
    # Zeitraum, den kein Abruf abdeckt (B-F-11)
    gap_from: Mapped[date | None] = mapped_column(Date)
    gap_to: Mapped[date | None] = mapped_column(Date)


class BalanceSnapshot(Base):
    """Von der Bank gemeldeter Saldo (B-K-06, B-UI-05)."""

    __tablename__ = "balance_snapshots"
    __table_args__ = (Index("ix_balance_snapshots_account", "account_id", "reported_at"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    balance_date: Mapped[date] = mapped_column(Date, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
