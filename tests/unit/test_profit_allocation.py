"""Tests for profit allocation (Stage 8, Requirement 14)."""

from cati.application.finance.profit_allocation import ProfitAllocationEngine
from cati.domain.profit_policy import ProfitHandling, ProfitPolicy


def test_reinvest_allocates_100_percent() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(handling=ProfitHandling.REINVEST)
    allocation = engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=10000,
        fees_minor_units=500,
        slippage_minor_units=200,
        policy=policy,
    )
    net = 10000 - 500 - 200  # 9300
    assert allocation.reinvest_minor_units == net
    assert allocation.reserve_minor_units == 0
    assert allocation.withdrawable_minor_units == 0

    summary = engine.get_summary("cust-1")
    assert summary.total_realized_net_minor_units == net
    assert summary.trade_count == 1


def test_protected_reserve_allocates_100_percent() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(handling=ProfitHandling.PROTECTED_RESERVE)
    allocation = engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=10000,
        fees_minor_units=0,
        slippage_minor_units=0,
        policy=policy,
    )
    assert allocation.reserve_minor_units == 10000
    assert allocation.reinvest_minor_units == 0
    assert allocation.withdrawable_minor_units == 0


def test_custom_allocates_by_percentage() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(
        handling=ProfitHandling.CUSTOM,
        reinvest_percentage=50,
        reserve_percentage=30,
        withdrawable_percentage=20,
    )
    allocation = engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=10000,
        fees_minor_units=0,
        slippage_minor_units=0,
        policy=policy,
    )
    assert allocation.reinvest_minor_units == 5000
    assert allocation.reserve_minor_units == 3000
    assert allocation.withdrawable_minor_units == 2000


def test_realized_vs_unrealized_distinction() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(handling=ProfitHandling.REINVEST)
    engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=5000,
        fees_minor_units=0,
        slippage_minor_units=0,
        policy=policy,
    )
    engine.record_unrealized_gain(
        customer_id="cust-1",
        symbol="ETH/USDT",
        unrealized_minor_units=3000,
    )
    summary = engine.get_summary("cust-1")
    assert summary.total_realized_net_minor_units == 5000
    assert summary.total_unrealized_minor_units == 3000


def test_loss_records_but_no_allocation() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(handling=ProfitHandling.REINVEST)
    allocation = engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=1000,
        fees_minor_units=2000,
        slippage_minor_units=100,
        policy=policy,
    )
    # Net is negative, so no allocation.
    assert allocation.reinvest_minor_units == 0
    assert allocation.reserve_minor_units == 0
    assert allocation.withdrawable_minor_units == 0

    summary = engine.get_summary("cust-1")
    assert summary.trade_count == 1


def test_customer_isolation() -> None:
    engine = ProfitAllocationEngine()
    policy = ProfitPolicy(handling=ProfitHandling.REINVEST)
    engine.record_realized_profit(
        customer_id="cust-1",
        symbol="BTC/USDT",
        gross_profit_minor_units=5000,
        fees_minor_units=0,
        slippage_minor_units=0,
        policy=policy,
    )
    engine.record_realized_profit(
        customer_id="cust-2",
        symbol="BTC/USDT",
        gross_profit_minor_units=3000,
        fees_minor_units=0,
        slippage_minor_units=0,
        policy=policy,
    )
    assert engine.customer_isolation_check("cust-1", "cust-2") is True
    assert engine.get_summary("cust-1").total_realized_net_minor_units == 5000
    assert engine.get_summary("cust-2").total_realized_net_minor_units == 3000
