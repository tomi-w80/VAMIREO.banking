"""Bankabruf

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-26 17:21:17.669257
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("simulated", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "banks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("blz", sa.String(length=8), nullable=False),
        sa.Column("bic", sa.String(length=11), nullable=True),
        sa.Column("url", sa.String(length=200), nullable=False),
        sa.Column("login_label", sa.String(length=60), nullable=False),
        sa.Column("hint", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint("blz ~ '^[0-9]{8}$'", name=op.f("ck_banks_blz")),
        sa.CheckConstraint("kind = 'simulation' OR url ~ '^https://'", name=op.f("ck_banks_url")),
        sa.CheckConstraint("kind IN ('fints', 'simulation')", name=op.f("ck_banks_kind")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_banks")),
        sa.UniqueConstraint("blz", name="uq_banks_blz"),
    )
    op.create_table(
        "bank_connections",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("bank_id", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("login_enc", sa.LargeBinary(), nullable=False),
        sa.Column("customer_enc", sa.LargeBinary(), nullable=True),
        sa.Column("pin_enc", sa.LargeBinary(), nullable=True),
        sa.Column("state_enc", sa.LargeBinary(), nullable=True),
        sa.Column("tan_method", sa.String(length=10), nullable=True),
        sa.Column("tan_method_name", sa.String(length=60), nullable=True),
        sa.Column("tan_medium", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("halt_reason", sa.String(length=30), nullable=True),
        sa.Column("approval_needed", sa.Boolean(), nullable=False),
        sa.Column("schedule", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint("status IN ('new', 'active', 'halted')", name=op.f("ck_bank_connections_status")),
        sa.ForeignKeyConstraint(["bank_id"], ["banks.id"], name=op.f("fk_bank_connections_bank_id_banks")),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name=op.f("fk_bank_connections_owner_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bank_connections")),
    )
    op.create_index("ix_bank_connections_owner_id", "bank_connections", ["owner_id"], unique=False)
    op.create_table(
        "notification_preferences",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("type", sa.String(length=40), nullable=False),
        sa.Column("email", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notification_preferences_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "type", name=op.f("pk_notification_preferences")),
    )
    op.create_table(
        "balance_snapshots",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("balance_date", sa.Date(), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name=op.f("fk_balance_snapshots_account_id_accounts"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_balance_snapshots")),
    )
    op.create_index("ix_balance_snapshots_account", "balance_snapshots", ["account_id", "reported_at"], unique=False)
    op.create_table(
        "connection_accounts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("connection_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("bank_key", sa.String(length=80), nullable=False),
        sa.Column("iban", sa.String(length=34), nullable=True),
        sa.Column("product", sa.String(length=60), nullable=True),
        sa.Column("holder", sa.String(length=100), nullable=True),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("can_balance", sa.Boolean(), nullable=False),
        sa.Column("can_transactions", sa.Boolean(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=True),
        sa.Column("ignored", sa.Boolean(), nullable=False),
        sa.Column("derive_opening", sa.Boolean(), nullable=False),
        sa.Column("synced_until", sa.Date(), nullable=True),
        sa.Column("history_days", sa.Integer(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("missing_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("NOT (ignored AND account_id IS NOT NULL)", name=op.f("ck_connection_accounts_ignored")),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_connection_accounts_account_id_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["bank_connections.id"],
            name=op.f("fk_connection_accounts_connection_id_bank_connections"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_connection_accounts")),
        sa.UniqueConstraint("connection_id", "bank_key", name="uq_connection_accounts_key"),
    )
    op.create_index(
        "uq_connection_accounts_account_id",
        "connection_accounts",
        ["account_id"],
        unique=True,
        postgresql_where=sa.text("account_id IS NOT NULL"),
    )
    op.create_table(
        "sync_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("connection_id", sa.UUID(), nullable=False),
        sa.Column("trigger", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("prompt", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.String(length=30), nullable=True),
        sa.Column("message", sa.String(length=500), nullable=True),
        sa.Column("bank_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("only_id", sa.UUID(), nullable=True),
        sa.Column("started_by", sa.UUID(), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("prompt IS NULL OR status = 'waiting'", name=op.f("ck_sync_runs_prompt")),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'waiting', 'done', 'partial', 'failed', 'approval', 'cancelled', 'expired')",
            name=op.f("ck_sync_runs_status"),
        ),
        sa.CheckConstraint("trigger IN ('setup', 'manual', 'schedule')", name=op.f("ck_sync_runs_trigger")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["bank_connections.id"],
            name=op.f("fk_sync_runs_connection_id_bank_connections"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["only_id"],
            ["connection_accounts.id"],
            name=op.f("fk_sync_runs_only_id_connection_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["started_by"], ["users.id"], name=op.f("fk_sync_runs_started_by_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    op.create_index("ix_sync_runs_connection_id", "sync_runs", ["connection_id", "created_at"], unique=False)
    op.create_index(
        "uq_sync_runs_open",
        "sync_runs",
        ["connection_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running', 'waiting')"),
    )
    op.create_table(
        "sync_results",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("run_id", sa.UUID(), nullable=False),
        sa.Column("connection_account_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("error", sa.String(length=30), nullable=True),
        sa.Column("messages", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("new_count", sa.Integer(), nullable=False),
        sa.Column("merged_count", sa.Integer(), nullable=False),
        sa.Column("known_count", sa.Integer(), nullable=False),
        sa.Column("pending_count", sa.Integer(), nullable=False),
        sa.Column("balance", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("balance_date", sa.Date(), nullable=True),
        sa.Column("gap_from", sa.Date(), nullable=True),
        sa.Column("gap_to", sa.Date(), nullable=True),
        sa.CheckConstraint("status IN ('ok', 'failed', 'skipped')", name=op.f("ck_sync_results_status")),
        sa.ForeignKeyConstraint(
            ["connection_account_id"],
            ["connection_accounts.id"],
            name=op.f("fk_sync_results_connection_account_id_connection_accounts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["sync_runs.id"], name=op.f("fk_sync_results_run_id_sync_runs"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_results")),
        sa.UniqueConstraint("run_id", "connection_account_id", name="uq_sync_results_account"),
    )
    op.add_column("transactions", sa.Column("pending", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.drop_constraint(op.f("ck_transactions_source"), "transactions")
    op.create_check_constraint(
        op.f("ck_transactions_source"),
        "transactions",
        "(source IN ('manual', 'bank') AND import_id IS NULL) OR (source = 'import' AND import_id IS NOT NULL)",
    )
    op.create_check_constraint(op.f("ck_transactions_pending"), "transactions", "source = 'bank' OR NOT pending")

    # Vorhandene Standardrollen erhalten die neuen Rechte; der Abgleich danach ändert bestehende Rollen nicht mehr
    conn = op.get_bind()
    for key, kind, role in (
        ("connections.manage", "object", "eltern"),
        ("system.banking.read", "system", "administrator"),
        ("system.banking.manage", "system", "administrator"),
    ):
        conn.execute(
            sa.text(
                "INSERT INTO permissions (key, category, description, kind) VALUES (:k, '', '', :t) "
                "ON CONFLICT (key) DO NOTHING"
            ),
            {"k": key, "t": kind},
        )
        conn.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_key) SELECT id, :k FROM roles WHERE key = :r "
                "ON CONFLICT DO NOTHING"
            ),
            {"k": key, "r": role},
        )


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
