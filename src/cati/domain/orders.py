"""Order domain model.

Pure domain logic: zero I/O, no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from .money import Money


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(str, Enum):
    PENDING = "pending"
    OPEN = "open"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


@dataclass
class Order:
    """A customer order intent.

    Attributes:
        id: server-generated order ID.
        customer_id: the customer who owns this order (isolation boundary).
        instrument: the instrument being traded.
        side: buy or sell.
        order_type: market or limit.
        quantity: amount to trade in minor units of the base currency.
        price: limit price (required for limit orders, ignored for market).
        status: current lifecycle status.
        created_at: when the order was created.
        updated_at: when the order last changed state.
        filled_quantity: amount already filled.
        client_order_id: optional customer-supplied idempotency key.
    """

    customer_id: str
    instrument: object  # Instrument (typed loosely to avoid import cycles in domain)
    side: OrderSide
    order_type: OrderType
    quantity: int
    price: Money | None = None
    status: OrderStatus = OrderStatus.PENDING
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    filled_quantity: int = 0
    client_order_id: str | None = None

    def is_open(self) -> bool:
        return self.status in (OrderStatus.PENDING, OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED)

    def is_terminal(self) -> bool:
        return self.status in (
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
        )

    def remaining_quantity(self) -> int:
        return max(0, self.quantity - self.filled_quantity)

    def can_be_cancelled(self) -> bool:
        return self.is_open()

    def mark_open(self) -> None:
        if self.status != OrderStatus.PENDING:
            raise ValueError(f"cannot mark {self.status} order as open")
        self.status = OrderStatus.OPEN
        self.updated_at = datetime.now(timezone.utc)

    def fill(self, quantity: int) -> None:
        if quantity <= 0:
            raise ValueError("fill quantity must be positive")
        if self.filled_quantity + quantity > self.quantity:
            raise ValueError("fill would exceed order quantity")
        self.filled_quantity += quantity
        if self.filled_quantity >= self.quantity:
            self.status = OrderStatus.FILLED
        else:
            self.status = OrderStatus.PARTIALLY_FILLED
        self.updated_at = datetime.now(timezone.utc)

    def cancel(self) -> None:
        if not self.can_be_cancelled():
            raise ValueError(f"cannot cancel order in status {self.status}")
        self.status = OrderStatus.CANCELLED
        self.updated_at = datetime.now(timezone.utc)

    def reject(self) -> None:
        if self.is_terminal():
            raise ValueError(f"cannot reject terminal order {self.status}")
        self.status = OrderStatus.REJECTED
        self.updated_at = datetime.now(timezone.utc)

    def __repr__(self) -> str:
        return f"Order(id={self.id}, symbol={getattr(self.instrument, 'symbol', '?')}, side={self.side.value}, status={self.status.value})"
