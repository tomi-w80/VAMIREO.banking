"""Auswertungen, Budgets und einstellbare Hinweise

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-26 20:56:19.041402
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "budgets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("category_id", sa.UUID(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.CheckConstraint("amount > 0", name=op.f("ck_budgets_amount")),
        sa.CheckConstraint("extract(day FROM month) = 1", name=op.f("ck_budgets_month")),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name=op.f("fk_budgets_category_id_categories"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_budgets_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_budgets")),
    )
    op.create_index("ix_budgets_category_id", "budgets", ["category_id"], unique=False)
    op.create_index(
        "uq_budgets_month",
        "budgets",
        [sa.literal_column("coalesce(user_id, '00000000-0000-0000-0000-000000000000')"), "category_id", "month"],
        unique=True,
    )
    op.create_table(
        "hidden_recurring",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_hidden_recurring_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "key", name=op.f("pk_hidden_recurring")),
    )
    op.create_table(
        "account_alerts",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("balance_below", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("statement_days", sa.Integer(), nullable=True),
        sa.Column("balance_reported", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint(
            "balance_below IS NOT NULL OR statement_days IS NOT NULL", name=op.f("ck_account_alerts_any")
        ),
        sa.CheckConstraint("statement_days BETWEEN 1 AND 400", name=op.f("ck_account_alerts_statement_days")),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name=op.f("fk_account_alerts_account_id_accounts"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_account_alerts_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "account_id", name=op.f("pk_account_alerts")),
    )
    op.create_index("ix_account_alerts_account_id", "account_alerts", ["account_id"], unique=False)
    op.add_column(
        "notification_preferences", sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False)
    )
    op.add_column("notification_preferences", sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True))
    op.add_column("notification_preferences", sa.Column("since", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f("ck_notification_preferences_amount"), "notification_preferences", "amount > 0")

    # Vorhandene Standardrollen erhalten das neue Recht; der Abgleich danach ändert bestehende Rollen nicht mehr
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "INSERT INTO permissions (key, category, description, kind) VALUES ('budgets.manage', '', '', 'object') "
            "ON CONFLICT (key) DO NOTHING"
        )
    )
    conn.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_key) SELECT id, 'budgets.manage' FROM roles "
            "WHERE key IN ('eltern', 'kind') ON CONFLICT DO NOTHING"
        )
    )


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
