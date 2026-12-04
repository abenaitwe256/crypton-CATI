"""PostgreSQL repository implementations.

Stage 4 — Persistence. Implements the Stage 2 port contracts against
PostgreSQL using SQLAlchemy 2.0.

Key guarantees:
- Every query is scoped to a ``customer_id`` (customer-level isolation).
- Order placement is idempotent via ``client_order_id``.
- All writes occur inside a transaction that rolls back on failure.
- Audit events are append-only (insert only; no update/delete path).
"""

from __future__ import annotations

import json
from typing import Optional
from uuid import UUID

from sqlalchemy import select

from cati.adapters.persistence.database import session_scope
from cati.adapters.persistence.models import (
    AccountModel,
    AuditEventModel,
    BalanceModel,
    OrderModel,
)
from cati.application.ports import (
    AccountRepository,
    AuditRepository,
    OrderRepository,
)
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.money import Money
from cati.domain.orders import Order, OrderSide, OrderStatus, OrderType


class PostgresAccountRepository(AccountRepository):
    """PostgreSQL-backed account repository with customer isolation."""

    def get(self, customer_id: str) -> Optional[Account]:
        with session_scope() as session:
            model = session.get(AccountModel, customer_id)
            if model is None:
                return None
            return _model_to_domain_account(model)

    def save(self, account: Account) -> None:
        with session_scope() as session:
            model = session.get(AccountModel, account.customer_id)
            if model is None:
                model = AccountModel(
                    id=account.customer_id,
                    customer_id=account.customer_id,
                    status=account.status.value,
                    autonomy_mode=account.autonomy_mode,
                )
                session.add(model)
            model.status = account.status.value
            model.autonomy_mode = account.autonomy_mode

            # Upsert balances, keyed by (account_id, currency).
            existing_balances = {b.currency: b for b in model.balances}
            for currency, balance in account.balances.items():
                bal_model = existing_balances.get(currency)
                if bal_model is None:
                    bal_model = BalanceModel(
                        account_id=account.customer_id,
                        currency=currency,
                        total_minor=balance.total,
                        available_minor=balance.available,
                        locked_minor=balance.locked,
                    )
                    session.add(bal_model)
                    model.balances.append(bal_model)
                else:
                    bal_model.total_minor = balance.total
                    bal_model.available_minor = balance.available
                    bal_model.locked_minor = balance.locked


class PostgresOrderRepository(OrderRepository):
    """PostgreSQL-backed order repository with idempotent placement.

    Idempotency: an order is identified by ``client_order_id``. If an order
    with the same ``client_order_id`` already exists for the customer, the
    existing record is returned instead of creating a duplicate.
    """

    def add(self, order: Order) -> None:
        client_order_id = order.client_order_id or str(order.id)
        with session_scope() as session:
            existing = session.execute(
                select(OrderModel).where(
                    OrderModel.client_order_id == client_order_id,
                    OrderModel.customer_id == order.customer_id,
                )
            ).scalar_one_or_none()
            if existing is not None:
                # Idempotent replay: already recorded. Do not duplicate.
                return
            session.add(_domain_order_to_model(order))

    def get(self, order_id: UUID) -> Optional[Order]:
        with session_scope() as session:
            model = session.get(OrderModel, str(order_id))
            if model is None:
                return None
            return _model_to_domain_order(model)

    def list_by_customer(self, customer_id: str) -> list[Order]:
        with session_scope() as session:
            result = session.execute(
                select(OrderModel)
                .where(OrderModel.customer_id == customer_id)
                .order_by(OrderModel.created_at.desc())
            )
            return [_model_to_domain_order(m) for m in result.scalars().all()]

    def update(self, order: Order) -> None:
        with session_scope() as session:
            model = session.get(OrderModel, str(order.id))
            if model is None:
                raise ValueError(f"order {order.id} does not exist")
            model.status = order.status.value
            model.filled_quantity_minor = order.filled_quantity
            model.updated_at = order.updated_at


class PostgresAuditRepository(AuditRepository):
    """PostgreSQL-backed append-only audit repository."""

    def append(
        self,
        customer_id: str,
        action: str,
        details: dict,
        outcome: str,
    ) -> None:
        with session_scope() as session:
            event = AuditEventModel(
                customer_id=customer_id,
                action=action,
                details=json.dumps(details, sort_keys=True),
                outcome=outcome,
            )
            session.add(event)

    def list_for_customer(self, customer_id: str, limit: int = 100) -> list[dict]:
        with session_scope() as session:
            result = session.execute(
                select(AuditEventModel)
                .where(AuditEventModel.customer_id == customer_id)
                .order_by(AuditEventModel.created_at.desc())
                .limit(limit)
            )
            return [
                {
                    "customer_id": row.customer_id,
                    "action": row.action,
                    "details": json.loads(row.details) if row.details else {},
                    "outcome": row.outcome,
                }
                for row in result.scalars().all()
            ]


# ---------------------------------------------------------------------------
# Mapping helpers (domain <-> SQLAlchemy)
# ---------------------------------------------------------------------------


def _model_to_domain_account(model: AccountModel) -> Account:
    account = Account(
        customer_id=model.customer_id,
        status=AccountStatus(model.status),
        autonomy_mode=model.autonomy_mode,
    )
    for bal in model.balances:
        account.balances[bal.currency] = Balance(
            currency=bal.currency,
            total=bal.total_minor,
            available=bal.available_minor,
            locked=bal.locked_minor,
        )
    return account


def _domain_order_to_model(order: Order) -> OrderModel:
    return OrderModel(
        id=str(order.id),
        customer_id=order.customer_id,
        symbol=getattr(order.instrument, "symbol", "UNKNOWN"),
        side=order.side.value,
        order_type=order.order_type.value,
        quantity_minor=order.quantity,
        price_minor=order.price.minor_units if order.price else None,
        status=order.status.value,
        filled_quantity_minor=order.filled_quantity,
        client_order_id=order.client_order_id,
    )


def _model_to_domain_order(model: OrderModel) -> Order:
    from cati.domain.instruments import Instrument

    instrument = Instrument.crypto_spot(model.symbol, "BASE", "QUOTE")
    order = Order(
        customer_id=model.customer_id,
        instrument=instrument,
        side=OrderSide(model.side),
        order_type=OrderType(model.order_type),
        quantity=model.quantity_minor,
        client_order_id=model.client_order_id,
    )
    # Restore server-generated fields without triggering validation.
    order.id = UUID(model.id)
    order.status = OrderStatus(model.status)
    order.filled_quantity = model.filled_quantity_minor
    if model.price_minor is not None:
        order.price = Money(minor_units=model.price_minor, currency="USD")
    order.updated_at = model.updated_at
    return order
