"""Tests for the simulated market data adapter (Stage 2).

Fail-closed behavior: unknown symbols and stale symbols are rejected.
"""

from datetime import datetime, timezone
from decimal import Decimal

from cati.adapters.marketdata.simulated import (
    SimulatedMarketData,
    SimulatedMarketDataError,
)


def _fixed_now() -> datetime:
    return datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)


def test_quote_deterministic_and_fresh() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    q = md.get_quote("BTC/USDT")
    assert q.symbol == "BTC/USDT"
    assert q.bid < q.ask
    assert q.last == Decimal("60000.00")
    assert q.timestamp == _fixed_now()
    assert md.is_fresh("BTC/USDT")


def test_unknown_symbol_rejected() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    try:
        md.get_quote("UNKNOWN/USDT")
        assert False, "expected SimulatedMarketDataError"
    except SimulatedMarketDataError:
        pass


def test_mark_stale_is_fail_closed() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    assert md.is_fresh("BTC/USDT")
    md.mark_stale("BTC/USDT")
    assert not md.is_fresh("BTC/USDT")


def test_order_book_shape() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    ob = md.get_order_book("BTC/USDT")
    assert ob.symbol == "BTC/USDT"
    assert len(ob.bids) == 3
    assert len(ob.asks) == 3
    # Bids should be descending, asks ascending.
    assert ob.bids[0][0] > ob.bids[1][0]
    assert ob.asks[0][0] < ob.asks[1][0]
