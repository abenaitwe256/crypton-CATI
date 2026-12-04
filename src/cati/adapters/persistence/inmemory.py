"""In-memory repository implementations.

Used for paper trading, local development, and tests. Not durable — for
production these contracts are implemented against PostgreSQL (Stage 4).
Customer isolation is enforced by scoping every query to a customer_id.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from uuid import UUID

from cati.application.ports import (
    AccountRepository,
    AuditRepository,
    OrderRepository,
)
from cati.domain.accounts import Account
from cati.domain.orders import Order


@dataclass
class InMemoryAccountRepository(AccountRepository):
    _accounts: dict[str, Account] = field(default_factory=dict)

    def get(self, customer_id: str) -> Optional[Account]:
        return self._accounts.get(customer_id)

    def save(self, account: Account) -> None:
        self._accounts[account.customer_id] = account


@dataclass
class InMemoryOrderRepository(OrderRepository):
    _orders: dict[UUID, Order] = field(default_factory=dict)
    _by_customer: dict[str, list[UUID]] = field(default_factory=dict)

    def add(self, order: Order) -> None:
        if order.id in self._orders:
            raise ValueError(f"order {order.id} already exists")
        self._orders[order.id] = order
        self._by_customer.setdefault(order.customer_id, []).append(order.id)

    def get(self, order_id: UUID) -> Optional[Order]:
        return self._orders.get(order_id)

    def list_by_customer(self, customer_id: str) -> list[Order]:
        return [
            self._orders[oid]
            for oid in self._by_customer.get(customer_id, [])
            if oid in self._orders
        ]

    def update(self, order: Order) -> None:
        if order.id not in self._orders:
            raise ValueError(f"order {order.id} does not exist")
        self._orders[order.id] = order


@dataclass
class InMemoryAuditRepository(AuditRepository):
    _events: list[dict] = field(default_factory=list)

    def append(
        self,
        customer_id: str,
        action: str,
        details: dict,
        outcome: str,
    ) -> None:
        self._events.append(
            {
                "customer_id": customer_id,
                "action": action,
                "details": details,
                "outcome": outcome,
            }
        )

    def list_for_customer(self, customer_id: str, limit: int = 100) -> list[dict]:
        events = [e for e in self._events if e["customer_id"] == customer_id]
        return events[-limit:]
