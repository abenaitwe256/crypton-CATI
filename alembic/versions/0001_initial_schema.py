"""Initial CATI schema.

Revision: 0001_initial_schema
Revises:
Create Date: 2026-12-05

Creates the core persistence tables:
- customers: registered customer identities
- accounts: durable customer accounts (autonomy mode, profit policy, status)
- balances: per-currency balances within an account
- orders: durable order records with idempotency via client_order_id
- audit_events: append-only audit log

Customer-level isolation: every customer-owned table carries customer_id,
and all application queries scope to it. Row Level Security policies can
be added in production.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_customers_email"),
    )
    op.create_index("ix_customers_email", "customers", ["email"], unique=False)

    op.create_table(
        "accounts",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column(
            "customer_id",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="active",
        ),
        sa.Column(
            "autonomy_mode",
            sa.String(length=32),
            nullable=False,
            server_default="ai_market_observer",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            name="fk_accounts_customer_id_customers",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_accounts_customer_id", "accounts", ["customer_id"], unique=False)

    op.create_table(
        "balances",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "account_id",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("total_minor", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "available_minor",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("locked_minor", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name="fk_balances_account_id_accounts",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "account_id",
            "currency",
            name="uq_balance_account_currency",
        ),
        sa.CheckConstraint(
            "total_minor >= 0", name="ck_balance_total_nonneg"
        ),
        sa.CheckConstraint(
            "available_minor >= 0", name="ck_balance_available_nonneg"
        ),
        sa.CheckConstraint(
            "locked_minor >= 0", name="ck_balance_locked_nonneg"
        ),
    )
    op.create_index("ix_balances_account_id", "balances", ["account_id"], unique=False)

    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("side", sa.String(length=16), nullable=False),
        sa.Column("order_type", sa.String(length=16), nullable=False),
        sa.Column("quantity_minor", sa.Integer(), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "filled_quantity_minor",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("client_order_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        # Idempotency key is per customer.
        sa.UniqueConstraint(
            "customer_id",
            "client_order_id",
            name="uq_orders_customer_client_order",
        ),
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], unique=False)

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "outcome IN ('success','rejected','failure')",
            name="ck_audit_outcome_valid",
        ),
    )
    op.create_index("ix_audit_events_customer_id", "audit_events", ["customer_id"], unique=False)


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("orders")
    op.drop_table("balances")
    op.drop_table("accounts")
    op.drop_table("customers")
