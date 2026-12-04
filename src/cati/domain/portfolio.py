"""Portfolio domain model.

Pure domain logic: zero I/O, no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from .money import Money


@dataclass
class Position:
    """A position in a single instrument.

    Attributes:
        instrument: the instrument.
        quantity: net quantity held (positive = long, negative = short).
        average_cost: average cost per unit in minor units of quote currency.
    """

    instrument: object  # Instrument
    quantity: int = 0
    average_cost: int = 0

    def is_flat(self) -> bool:
        return self.quantity == 0

    def market_value(self, current_price: Money) -> Money:
        """Mark-to-market value of the position."""
        if current_price.currency != getattr(self.instrument, "quote_currency", "USD"):
            raise ValueError("price currency must match instrument quote currency")
        return Money(
            minor_units=self.quantity * current_price.minor_units, currency=current_price.currency
        )


@dataclass
class Portfolio:
    """A customer portfolio.

    Attributes:
        customer_id: the customer who owns this portfolio (isolation boundary).
        positions: map of instrument symbol -> Position.
        cash: map of currency code -> Money.
        updated_at: when the portfolio last changed.
    """

    customer_id: str
    positions: dict[str, Position] = field(default_factory=dict)
    cash: dict[str, Money] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def get_position(self, symbol: str) -> Position | None:
        return self.positions.get(symbol)

    def get_cash(self, currency: str) -> Money | None:
        return self.cash.get(currency)

    def total_equity(self, prices: dict[str, Money]) -> Money | None:
        """Total portfolio equity given current prices.

        Returns None if any position lacks a price (fail-closed).
        """
        total_minor = 0
        currency: str | None = None
        for symbol, position in self.positions.items():
            price = prices.get(symbol)
            if price is None:
                return None
            if currency is None:
                currency = price.currency
            elif price.currency != currency:
                return None
            total_minor += position.quantity * price.minor_units
        for curr, money in self.cash.items():
            if currency is None:
                currency = curr
            elif curr != currency:
                return None
            total_minor += money.minor_units
        if currency is None:
            return None
        return Money(minor_units=total_minor, currency=currency)
