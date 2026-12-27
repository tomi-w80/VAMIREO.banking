"""Korrekturen in der Vorschau, Schlagwörter, Belege, Vorlagen und überwachte Ordner

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-27 07:29:11.909837
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "account_inboxes",
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("folder", sa.String(length=60), nullable=False),
        sa.Column("automatic", sa.Boolean(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("last_file_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=300), nullable=True),
        sa.CheckConstraint("folder ~ '^[a-z0-9][a-z0-9_-]{0,59}$'", name=op.f("ck_account_inboxes_folder")),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name=op.f("fk_account_inboxes_account_id_accounts"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_account_inboxes_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_account_inboxes")),
    )
    op.create_index("uq_account_inboxes_folder", "account_inboxes", ["folder"], unique=True)
    op.create_table(
        "booking_templates",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("counterparty_name", sa.String(length=140), nullable=True),
        sa.Column("purpose", sa.String(length=500), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("tags", postgresql.ARRAY(sa.String(length=40)), server_default="{}", nullable=False),
        sa.Column("category_id", sa.UUID(), nullable=True),
        sa.Column("counter_account_id", sa.UUID(), nullable=True),
        sa.Column("interval", sa.String(length=10), nullable=False),
        sa.Column("first_date", sa.Date(), nullable=False),
        sa.Column("next_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("automatic", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "interval IN ('weekly', 'biweekly', 'monthly', 'quarterly', 'halfyearly', 'yearly')",
            name=op.f("ck_booking_templates_interval"),
        ),
        sa.CheckConstraint("amount <> 0", name=op.f("ck_booking_templates_amount")),
        sa.CheckConstraint("cardinality(tags) <= 10", name=op.f("ck_booking_templates_tags")),
        sa.CheckConstraint("counter_account_id <> account_id", name=op.f("ck_booking_templates_counter")),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name=op.f("fk_booking_templates_account_id_accounts"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_booking_templates_category_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["counter_account_id"],
            ["accounts.id"],
            name=op.f("fk_booking_templates_counter_account_id_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_booking_templates_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_booking_templates")),
    )
    op.create_index("ix_booking_templates_account_id", "booking_templates", ["account_id"], unique=False)
    op.create_index("ix_booking_templates_next_date", "booking_templates", ["next_date"], unique=False)
    op.create_table(
        "receipts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("transaction_id", sa.UUID(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime", sa.String(length=40), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "mime IN ('application/pdf', 'image/jpeg', 'image/png', 'image/webp')", name=op.f("ck_receipts_mime")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_receipts_created_by_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_receipts_transaction_id_transactions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_receipts")),
    )
    op.create_index("ix_receipts_transaction_id", "receipts", ["transaction_id"], unique=False)
    op.add_column(
        "statement_import_rows", sa.Column("original", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "transactions", sa.Column("tags", postgresql.ARRAY(sa.String(length=40)), server_default="{}", nullable=False)
    )
    op.add_column(
        "transactions", sa.Column("adjustment", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.add_column("transactions", sa.Column("corrected", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_index("ix_transactions_tags", "transactions", ["tags"], unique=False, postgresql_using="gin")
    op.create_check_constraint(op.f("ck_transactions_tags"), "transactions", "cardinality(tags) <= 10")


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
