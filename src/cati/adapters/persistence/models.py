"""SQLAlchemy table models for durable CATI state.

Stage 4 — Persistence. These models map to PostgreSQL tables and are the
single source of truth for the relational schema. Repository adapters
convert between these models and the pure domain models in
``cati.domain``.

Customer-level isolation is enforced at the schema level: every
customer-owned table carries a ``customer_id`` column, and all queries are
scoped to it. PostgreSQL Row Level Security policies can be added on top
in production (see docs/security/authorization-and-audit.md).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class CustomerModel(Base):
    """Registered customer account identity."""

    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    accounts: Mapped[list["AccountModel"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class AccountModel(Base):
    """Durable customer account with autonomy mode and profit policy."""

    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    autonomy_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ai_market_observer"
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    customer = relationship("CustomerModel", back_populates="accounts")
    balances: Mapped[list["BalanceModel"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class BalanceModel(Base):
    """Per-currency balance within an account.

    (account_id, currency) is unique so each currency appears once per
    account.
    """

    __tablename__ = "balances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("accounts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    total_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("account_id", "currency", name="uq_balance_account_currency"),
        CheckConstraint("total_minor >= 0", name="ck_balance_total_nonneg"),
        CheckConstraint("available_minor >= 0", name="ck_balance_available_nonneg"),
        CheckConstraint("locked_minor >= 0", name="ck_balance_locked_nonneg"),
    )

    account = relationship("AccountModel", back_populates="balances")


class OrderModel(Base):
    """Durable order record. Idempotency is enforced via ``client_order_id``."""

    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # UUID as string
    customer_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    side: Mapped[str] = mapped_column(String(16), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    price_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    filled_quantity_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    client_order_id: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        # Idempotency key is per customer: the same client_order_id may be
        # reused by different customers, but not twice by the same customer.
        UniqueConstraint(
            "customer_id",
            "client_order_id",
            name="uq_orders_customer_client_order",
        ),
    )


class AuditEventModel(Base):
    """Append-only audit event. Never updated or deleted after insert."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('success','rejected','failure')",
            name="ck_audit_outcome_valid",
        ),
    )
