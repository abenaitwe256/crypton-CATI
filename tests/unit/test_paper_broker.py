"""Tests for the paper broker adapter (Stage 2).

No real orders are placed. All execution is simulated against simulated
market data. Fail-closed: stale market data rejects orders.
"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import (
    SimulatedMarketData,
    SimulatedMarketDataError,
)


def _fixed_now() -> datetime:
    return datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)


def test_market_buy_fills_at_ask() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    broker = PaperBroker(md)
    result = broker.place_order(
        customer_id="cust-1",
        symbol="BTC/USDT",
        side="buy",
        quantity=Decimal("0.001"),
        price=None,
    )
    assert result.status == "filled"
    assert result.filled_quantity == Decimal("0.001")
    assert result.average_price is not None
    assert result.average_price > Decimal("60000.00")  # ask is above mid


def test_market_sell_fills_at_bid() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    broker = PaperBroker(md)
    result = broker.place_order(
        customer_id="cust-1",
        symbol="BTC/USDT",
        side="sell",
        quantity=Decimal("0.001"),
        price=None,
    )
    assert result.status == "filled"
    assert result.average_price is not None
    assert result.average_price < Decimal("60000.00")  # bid is below mid


def test_unknown_symbol_rejects() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    broker = PaperBroker(md)
    try:
        broker.place_order(
            customer_id="cust-1",
            symbol="UNKNOWN/USDT",
            side="buy",
            quantity=Decimal("0.001"),
            price=None,
        )
        assert False, "expected SimulatedMarketDataError for unknown symbol"
    except SimulatedMarketDataError:
        pass


def test_limit_order_rejected_when_market_unfavorable() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    broker = PaperBroker(md)
    # Buy limit below the ask: should not fill.
    result = broker.place_order(
        customer_id="cust-1",
        symbol="BTC/USDT",
        side="buy",
        quantity=Decimal("0.001"),
        price=Decimal("1.00"),  # far below market
    )
    assert result.status == "rejected"
    assert result.filled_quantity == Decimal("0")


def test_get_order_returns_placed_order() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    broker = PaperBroker(md)
    placed = broker.place_order(
        customer_id="cust-1",
        symbol="BTC/USDT",
        side="buy",
        quantity=Decimal("0.001"),
        price=None,
    )
    fetched = broker.get_order("cust-1", placed.order_id)
    assert fetched is not None
    assert fetched.order_id == placed.order_id


def test_get_order_unknown_returns_none() -> None:
    broker = PaperBroker(SimulatedMarketData({}, _fixed_now))
    assert broker.get_order("cust-1", uuid4()) is None


def test_stale_market_data_rejects_order() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    md.mark_stale("BTC/USDT")
    broker = PaperBroker(md)
    try:
        broker.place_order(
            customer_id="cust-1",
            symbol="BTC/USDT",
            side="buy",
            quantity=Decimal("0.001"),
            price=None,
        )
        assert False, "expected SimulatedMarketDataError for stale market data"
    except SimulatedMarketDataError:
        pass
