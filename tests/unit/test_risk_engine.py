"""Unit tests for the deterministic risk engine.

Requirement 6: independent deterministic risk engine with final veto.
No AI model may override risk controls. Fail-closed on uncertainty.
"""

from cati.domain.risk import (
    RiskEngine,
    RiskEngineVerdict,
    RiskLimits,
    RiskRule,
    RiskVerdict,
)


def _limits(**overrides) -> RiskLimits:
    base = dict(
        customer_id="cust-1",
        max_order_size_minor_units=100000,  # 1,000.00
        max_daily_exposure_minor_units=500000,  # 5,000.00
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,  # 10.00
        kill_switch_active=False,
        live_trading_enabled=False,
    )
    base.update(overrides)
    return RiskLimits(**base)


def _evaluate(engine: RiskEngine, **overrides) -> RiskEngineVerdict:
    base = dict(
        order_quantity_minor_units=100,
        order_value_minor_units=5000,
        instrument_symbol="BTC/USDT",
        position_quantity=0,
        available_balance_minor_units=50000,
        daily_exposure_so_far_minor_units=0,
        portfolio_equity_minor_units=100000,
        market_data_fresh_seconds=5,
        authorization_allowed=True,
    )
    base.update(overrides)
    return engine.evaluate_order(**base)


def test_live_trading_disabled_rejects_by_default() -> None:
    """Live trading is disabled by default → fail-closed."""
    engine = RiskEngine(limits=_limits(live_trading_enabled=False))
    verdict = _evaluate(engine)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.LIVE_TRADING_DISABLED for c in verdict.checks)


def test_live_trading_enabled_can_approve() -> None:
    """With live trading enabled and all checks green, order is approved."""
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine)
    assert verdict.is_approved
    assert verdict.overall == RiskVerdict.APPROVED


def test_kill_switch_rejects() -> None:
    engine = RiskEngine(limits=_limits(kill_switch_active=True))
    verdict = _evaluate(engine)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.KILL_SWITCH_ACTIVE for c in verdict.checks)


def test_authorization_denied_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, authorization_allowed=False)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.AUTHORIZATION_DENIED for c in verdict.checks)


def test_stale_market_data_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, market_data_fresh_seconds=120)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MARKET_DATA_STALE for c in verdict.checks)


def test_unknown_market_data_rejects_fail_closed() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, market_data_fresh_seconds=None)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MARKET_DATA_STALE for c in verdict.checks)


def test_unknown_balance_rejects_fail_closed() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, available_balance_minor_units=-1)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.BALANCE_UNKNOWN for c in verdict.checks)


def test_below_minimum_balance_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, available_balance_minor_units=500)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MIN_BALANCE_REQUIRED for c in verdict.checks)


def test_order_too_large_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, order_value_minor_units=200000)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MAX_ORDER_SIZE for c in verdict.checks)


def test_daily_exposure_exceeded_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(
        engine,
        order_value_minor_units=400000,
        daily_exposure_so_far_minor_units=200000,
    )
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MAX_DAILY_EXPOSURE for c in verdict.checks)


def test_position_concentration_exceeded_rejects() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    # order value 50,000 on 100,000 equity = 50% concentration > 20% max
    verdict = _evaluate(engine, order_value_minor_units=50000, portfolio_equity_minor_units=100000)
    assert verdict.overall == RiskVerdict.REJECTED
    assert any(c.rule == RiskRule.MAX_POSITION_CONCENTRATION for c in verdict.checks)


def test_multiple_rejections_all_reported() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(
        engine,
        authorization_allowed=False,
        market_data_fresh_seconds=None,
        available_balance_minor_units=-1,
    )
    assert verdict.overall == RiskVerdict.REJECTED
    rules = {c.rule for c in verdict.checks if c.verdict == RiskVerdict.REJECTED}
    assert RiskRule.AUTHORIZATION_DENIED in rules
    assert RiskRule.MARKET_DATA_STALE in rules
    assert RiskRule.BALANCE_UNKNOWN in rules


def test_rejection_reasons_property() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    verdict = _evaluate(engine, market_data_fresh_seconds=120)
    assert "market data stale" in verdict.rejection_reasons[0].lower()


def test_deterministic_same_inputs_same_output() -> None:
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    v1 = _evaluate(engine)
    v2 = _evaluate(engine)
    assert v1.overall == v2.overall
    assert len(v1.checks) == len(v2.checks)


def test_ai_cannot_override_risk_engine() -> None:
    """The risk engine has final veto regardless of any AI input.

    This test documents the invariant: there is no parameter for AI
    confidence, AI signal, or AI override in evaluate_order.
    """
    engine = RiskEngine(limits=_limits(live_trading_enabled=True))
    # Even with ideal conditions, if any single rule fails, rejected.
    verdict = _evaluate(engine, market_data_fresh_seconds=None)
    assert verdict.overall == RiskVerdict.REJECTED
