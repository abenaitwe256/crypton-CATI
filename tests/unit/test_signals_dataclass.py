"""Tests for Signal and Opportunity dataclasses (Stage 5)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from cati.application.analysis.signals import (
    Opportunity,
    Signal,
    SignalConfidence,
    SignalDecision,
)


def test_signal_is_actionable_buy() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        position_size=Decimal("0.001"),
    )
    assert s.is_actionable() is True


def test_signal_is_actionable_sell() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.SELL,
        position_size=Decimal("0.001"),
    )
    assert s.is_actionable() is True


def test_signal_not_actionable_no_trade() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.NO_TRADE,
        position_size=Decimal("0"),
    )
    assert s.is_actionable() is False


def test_signal_not_actionable_hold() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.HOLD,
        position_size=Decimal("0.001"),
    )
    assert s.is_actionable() is False


def test_signal_not_actionable_zero_size() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        position_size=Decimal("0"),
    )
    assert s.is_actionable() is False


def test_signal_freshness() -> None:
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        data_freshness_seconds=5,
    )
    assert s.is_fresh(max_age_seconds=60) is True
    assert s.is_fresh(max_age_seconds=1) is False


def test_signal_expired() -> None:
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    s = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        expires_at=past,
    )
    assert s.is_fresh(max_age_seconds=60) is False


def test_opportunity_tradable_gates() -> None:
    good = Opportunity(
        symbol="BTC/USDT",
        asset_class="crypto_spot",
        exchange="simulated",
        score=75.0,
        expected_net_profitability=Decimal("0.005"),
        confidence=SignalConfidence.HIGH,
        liquidity_score=80.0,
        execution_quality_score=80.0,
        downside_risk_score=20.0,
        volatility=Decimal("0.001"),
    )
    assert good.is_tradable() is True

    low_score = Opportunity(
        symbol="X/USDT",
        asset_class="crypto_spot",
        exchange="simulated",
        score=10.0,
        expected_net_profitability=Decimal("0"),
        confidence=SignalConfidence.LOW,
        liquidity_score=5.0,
        execution_quality_score=5.0,
        downside_risk_score=90.0,
        volatility=Decimal("0.1"),
    )
    assert low_score.is_tradable() is False

    high_downside = Opportunity(
        symbol="Y/USDT",
        asset_class="crypto_spot",
        exchange="simulated",
        score=80.0,
        expected_net_profitability=Decimal("0.01"),
        confidence=SignalConfidence.HIGH,
        liquidity_score=90.0,
        execution_quality_score=90.0,
        downside_risk_score=90.0,
        volatility=Decimal("0.1"),
    )
    assert high_downside.is_tradable() is False
