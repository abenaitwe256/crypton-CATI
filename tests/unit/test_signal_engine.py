"""Tests for the signal engine (Stage 5)."""

from decimal import Decimal

from cati.application.analysis.discovery import Opportunity
from cati.application.analysis.engine import SignalEngine
from cati.application.analysis.signals import (
    SignalConfidence,
    SignalDecision,
)


def _opportunity(
    score: float = 80.0,
    confidence: SignalConfidence = SignalConfidence.HIGH,
    downside_risk: float = 20.0,
    liquidity: float = 80.0,
    exec_quality: float = 80.0,
) -> Opportunity:
    return Opportunity(
        symbol="BTC/USDT",
        asset_class="crypto_spot",
        exchange="simulated",
        score=score,
        expected_net_profitability=Decimal("0.005"),
        confidence=confidence,
        liquidity_score=liquidity,
        execution_quality_score=exec_quality,
        downside_risk_score=downside_risk,
        volatility=Decimal("0.001"),
        reasons=["low estimated downside risk"],
    )


def test_signal_engine_buy_signal() -> None:
    engine = SignalEngine()
    opp = _opportunity()
    signal = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=1000000,  # 10,000.00
    )
    assert signal.decision == SignalDecision.BUY
    assert signal.symbol == "BTC/USDT"
    assert signal.position_size > 0
    assert signal.entry_price is not None
    assert signal.stop_loss is not None
    assert signal.stop_loss < signal.entry_price
    assert signal.take_profit is not None
    assert signal.take_profit > signal.entry_price
    assert signal.leverage == Decimal("1.0")
    assert signal.risk_factors == [] or all(
        "leverage" not in rf.lower() for rf in signal.risk_factors
    )


def test_signal_engine_no_trade_low_quality() -> None:
    engine = SignalEngine()
    opp = _opportunity(
        score=10.0,
        confidence=SignalConfidence.LOW,
        downside_risk=90.0,
        liquidity=5.0,
    )
    signal = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=1000000,
    )
    assert signal.decision == SignalDecision.NO_TRADE
    assert signal.position_size == Decimal("0")


def test_signal_engine_insufficient_capital() -> None:
    engine = SignalEngine()
    opp = _opportunity()
    signal = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=0,  # no capital
    )
    assert signal.decision == SignalDecision.NO_TRADE


def test_signal_engine_no_leverage() -> None:
    """Leverage must never exceed 1.0 without separate authorization."""
    engine = SignalEngine()
    opp = _opportunity()
    signal = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=1000000,
    )
    assert signal.leverage == Decimal("1.0")


def test_signal_engine_deterministic() -> None:
    engine = SignalEngine()
    opp = _opportunity()
    s1 = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=1000000,
    )
    s2 = engine.generate(
        opportunity=opp,
        current_price=Decimal("60000.00"),
        customer_id="cust-1",
        available_capital_minor=1000000,
    )
    assert s1.position_size == s2.position_size
    assert s1.entry_price == s2.entry_price
    assert s1.stop_loss == s2.stop_loss
