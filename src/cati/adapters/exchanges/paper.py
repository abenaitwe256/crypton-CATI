"""Paper broker adapter.

Simulates trade execution against simulated market data. Used for paper
trading and local development. Never places real orders. All quantities use
Decimal arithmetic; fractional quantities are supported.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from cati.adapters.marketdata.simulated import SimulatedMarketData


@dataclass(frozen=True)
class PaperOrderResult:
    order_id: UUID
    symbol: str
    status: str
    filled_quantity: Decimal
    average_price: Decimal | None
    timestamp: datetime


class PaperBroker:
    """Simulated broker that fills market orders at the simulated ask/bid."""

    def __init__(self, market_data: SimulatedMarketData) -> None:
        self._market = market_data
        self._orders: dict[UUID, PaperOrderResult] = {}

    def place_order(
        self,
        customer_id: str,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal | None,
    ) -> PaperOrderResult:
        symbol = symbol.upper()
        quote = self._market.get_quote(symbol)  # raises if unknown/stale
        order_id = uuid4()
        timestamp = quote.timestamp

        if side.lower() == "buy":
            fill_price = quote.ask
        elif side.lower() == "sell":
            fill_price = quote.bid
        else:
            raise ValueError(f"unknown side: {side}")

        if price is not None:
            # Limit orders: only fill if market price is acceptable.
            if side.lower() == "buy" and fill_price > price:
                result = PaperOrderResult(
                    order_id=order_id,
                    symbol=symbol,
                    status="rejected",
                    filled_quantity=Decimal("0"),
                    average_price=None,
                    timestamp=timestamp,
                )
                self._orders[order_id] = result
                return result
            if side.lower() == "sell" and fill_price < price:
                result = PaperOrderResult(
                    order_id=order_id,
                    symbol=symbol,
                    status="rejected",
                    filled_quantity=Decimal("0"),
                    average_price=None,
                    timestamp=timestamp,
                )
                self._orders[order_id] = result
                return result

        result = PaperOrderResult(
            order_id=order_id,
            symbol=symbol,
            status="filled",
            filled_quantity=quantity,
            average_price=fill_price,
            timestamp=timestamp,
        )
        self._orders[order_id] = result
        return result

    def cancel_order(self, customer_id: str, order_id: UUID) -> bool:
        order = self._orders.get(order_id)
        if order is None:
            return False
        if order.status in ("filled", "cancelled", "rejected"):
            return False
        # Paper orders fill immediately, so nothing is ever open long enough
        # to cancel in practice; keep the contract honored.
        return False

    def get_order(self, customer_id: str, order_id: UUID) -> PaperOrderResult | None:
        return self._orders.get(order_id)

    def get_positions(self, customer_id: str) -> list:
        return []

    def get_balances(self, customer_id: str) -> dict[str, Decimal]:
        return {}
