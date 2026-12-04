"""Tests for the market discovery engine (Stage 5).

Uses the simulated market data adapter. No real market data is used.
"""

from datetime import datetime, timezone
from decimal import Decimal

from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.application.analysis.discovery import (
    DiscoveryConfig,
    MarketDiscoveryEngine,
)


def _fixed_now() -> datetime:
    return datetime.now(timezone.utc)


def test_discovers_ranked_opportunities() -> None:
    feed = SimulatedMarketData(
        {"BTC/USDT": Decimal("60000.00"), "ETH/USDT": Decimal("3000.00")},
        _fixed_now,
    )
    config = DiscoveryConfig(
        eligible_symbols=["BTC/USDT", "ETH/USDT"],
        exchange="simulated",
    )
    engine = MarketDiscoveryEngine(feed, config)
    opps = engine.discover()

    assert len(opps) == 2
    # Sorted by score descending.
    assert opps[0].score >= opps[1].score
    for opp in opps:
        assert opp.exchange == "simulated"
        assert opp.asset_class == "crypto_spot"
        assert opp.data_freshness_seconds >= 0


def test_stale_symbol_skipped_fail_closed() -> None:
    feed = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    feed.mark_stale("BTC/USDT")
    config = DiscoveryConfig(eligible_symbols=["BTC/USDT"])
    engine = MarketDiscoveryEngine(feed, config)
    opps = engine.discover()
    assert opps == []


def test_unknown_symbol_skipped() -> None:
    feed = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, _fixed_now)
    config = DiscoveryConfig(eligible_symbols=["UNKNOWN/USDT"])
    engine = MarketDiscoveryEngine(feed, config)
    opps = engine.discover()
    assert opps == []


def test_empty_symbol_list_returns_empty() -> None:
    feed = SimulatedMarketData({}, _fixed_now)
    config = DiscoveryConfig(eligible_symbols=[])
    engine = MarketDiscoveryEngine(feed, config)
    assert engine.discover() == []
