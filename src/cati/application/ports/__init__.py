"""Provider contracts (ports).

These protocols define every boundary between the CATI domain layer and
infrastructure adapters. Adapters implement these ports; the domain and
application layers depend only on the protocols, never on a concrete
provider. This keeps CATI provider-neutral and testable in simulation.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable
from uuid import UUID

from cati.domain.accounts import Account
from cati.domain.orders import Order
from cati.domain.portfolio import Position


@runtime_checkable
class ClockPort(Protocol):
    """An injectable clock for deterministic time in tests."""

    def now(self) -> datetime: ...


@runtime_checkable
class Quote(Protocol):
    """A market data quote for a symbol."""

    symbol: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    timestamp: datetime


@runtime_checkable
class OrderBook(Protocol):
    """A level-1 order book snapshot."""

    symbol: str
    bids: list[tuple[Decimal, Decimal]]  # (price, size)
    asks: list[tuple[Decimal, Decimal]]
    timestamp: datetime


@runtime_checkable
class MarketDataPort(Protocol):
    """Read-only market data. Fail-closed: stale or missing data is rejected."""

    def get_quote(self, symbol: str) -> Quote: ...
    def get_order_book(self, symbol: str) -> OrderBook: ...
    def get_historical(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[tuple[datetime, Decimal, Decimal, Decimal, Decimal]]: ...
    def is_fresh(self, symbol: str, max_age_seconds: int = 60) -> bool: ...


@runtime_checkable
class OrderResult(Protocol):
    """Result of an order placement."""

    order_id: UUID
    symbol: str
    status: str
    filled_quantity: Decimal
    average_price: Decimal | None
    timestamp: datetime


@runtime_checkable
class BrokerPort(Protocol):
    """Trade execution port. Paper and live adapters implement this."""

    def place_order(
        self,
        customer_id: str,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal | None,
    ) -> OrderResult: ...
    def cancel_order(self, customer_id: str, order_id: UUID) -> bool: ...
    def get_order(self, customer_id: str, order_id: UUID) -> OrderResult | None: ...
    def get_positions(self, customer_id: str) -> list[Position]: ...
    def get_balances(self, customer_id: str) -> dict[str, Decimal]: ...


@runtime_checkable
class AccountRepository(Protocol):
    def get(self, customer_id: str) -> Account | None: ...
    def save(self, account: Account) -> None: ...


@runtime_checkable
class OrderRepository(Protocol):
    def add(self, order: Order) -> None: ...
    def get(self, order_id: UUID) -> Order | None: ...
    def list_by_customer(self, customer_id: str) -> list[Order]: ...
    def update(self, order: Order) -> None: ...


@runtime_checkable
class AuditRepository(Protocol):
    def append(
        self,
        customer_id: str,
        action: str,
        details: dict,
        outcome: str,
    ) -> None: ...
    def list_for_customer(self, customer_id: str, limit: int = 100) -> list[dict]: ...


@runtime_checkable
class NotifierPort(Protocol):
    def notify(self, customer_id: str, message: str, severity: str = "info") -> None: ...
