"""Tests for the execution orchestrator (Stage 6)."""

from datetime import datetime, timezone
from decimal import Decimal

from cati.application.analysis.signals import Signal, SignalDecision
from cati.application.analysis.validation import SignalValidator
from cati.application.execution.orchestrator import (
    ExecutionOrchestrator,
    ExecutionConfig,
    ExecutionResult,
)
from cati.application.supervision.types import TradeQuota
from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.adapters.persistence.inmemory import (
    InMemoryAuditRepository,
    InMemoryOrderRepository,
)
from cati.domain.risk import RiskEngine, RiskLimits


def _signal(
    decision: SignalDecision = SignalDecision.BUY,
    position_size: Decimal = Decimal("0.001"),
    capital_required: Decimal = Decimal("500.00"),
    data_freshness_seconds: int = 5,
) -> Signal:
    return Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=decision,
        entry_price=Decimal("60000.00"),
        stop_loss=Decimal("59000.00"),
        take_profit=Decimal("61000.00"),
        position_size=position_size,
        capital_required=capital_required,
        risk_reward_ratio=Decimal("2.0"),
        data_freshness_seconds=data_freshness_seconds,
    )


def _orchestrator(live_trading_enabled: bool = False):
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, lambda: datetime.now(timezone.utc))
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()
    audit_repo = InMemoryAuditRepository()
    validator = SignalValidator()
    risk_limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=live_trading_enabled,
    )
    risk_engine = RiskEngine(risk_limits)
    return ExecutionOrchestrator(
        broker=broker,
        order_repo=order_repo,
        audit_repo=audit_repo,
        risk_engine=risk_engine,
        risk_limits=risk_limits,
        validator=validator,
        config=ExecutionConfig(live_trading_enabled=live_trading_enabled),
    )


def test_live_trading_disabled_rejects() -> None:
    orch = _orchestrator(live_trading_enabled=False)
    outcome = orch.execute_signal(signal=_signal(), customer_id="cust-1")
    assert outcome.result == ExecutionResult.LIVE_TRADING_DISABLED


def test_no_trade_signal_accepted_no_order() -> None:
    orch = _orchestrator(live_trading_enabled=True)
    outcome = orch.execute_signal(
        signal=_signal(decision=SignalDecision.NO_TRADE), customer_id="cust-1"
    )
    assert outcome.result == ExecutionResult.ACCEPTED
    assert outcome.order_id is None


def test_executed_when_live_and_valid() -> None:
    orch = _orchestrator(live_trading_enabled=True)
    outcome = orch.execute_signal(
        signal=_signal(), customer_id="cust-1", available_capital_minor=1000000
    )
    assert outcome.result == ExecutionResult.EXECUTED
    assert outcome.order_id is not None


def test_duplicate_order_prevented() -> None:
    orch = _orchestrator(live_trading_enabled=True)
    signal = _signal()
    first = orch.execute_signal(
        signal=signal, customer_id="cust-1", available_capital_minor=1000000
    )
    assert first.result == ExecutionResult.EXECUTED
    second = orch.execute_signal(
        signal=signal, customer_id="cust-1", available_capital_minor=1000000
    )
    assert second.result == ExecutionResult.DUPLICATE


def test_risk_engine_rejects_large_order() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, lambda: datetime.now(timezone.utc))
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()
    audit_repo = InMemoryAuditRepository()
    validator = SignalValidator()
    # Tiny max order size -> risk rejects
    risk_limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=100,  # very small
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=True,
    )
    risk_engine = RiskEngine(risk_limits)
    orch = ExecutionOrchestrator(
        broker=broker,
        order_repo=order_repo,
        audit_repo=audit_repo,
        risk_engine=risk_engine,
        risk_limits=risk_limits,
        validator=validator,
        config=ExecutionConfig(live_trading_enabled=True),
    )
    outcome = orch.execute_signal(signal=_signal(), customer_id="cust-1")
    assert outcome.result == ExecutionResult.REJECTED_RISK


def test_quota_blocks_execution() -> None:
    md = SimulatedMarketData({"BTC/USDT": Decimal("60000.00")}, lambda: datetime.now(timezone.utc))
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()
    audit_repo = InMemoryAuditRepository()
    validator = SignalValidator()
    risk_limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=True,
    )
    risk_engine = RiskEngine(risk_limits)
    quota = TradeQuota(
        customer_id="cust-1",
        max_simultaneous_open_positions=0,  # no positions allowed
    )
    orch = ExecutionOrchestrator(
        broker=broker,
        order_repo=order_repo,
        audit_repo=audit_repo,
        risk_engine=risk_engine,
        risk_limits=risk_limits,
        validator=validator,
        quota=quota,
        config=ExecutionConfig(live_trading_enabled=True),
    )
    outcome = orch.execute_signal(
        signal=_signal(),
        customer_id="cust-1",
        current_open_positions=1,  # already at quota
    )
    assert outcome.result == ExecutionResult.REJECTED_QUOTA


def test_stale_data_rejected_by_validation() -> None:
    orch = _orchestrator(live_trading_enabled=True)
    outcome = orch.execute_signal(
        signal=_signal(data_freshness_seconds=None),
        customer_id="cust-1",
        available_capital_minor=1000000,
    )
    # Validation fail-closes on unknown market data freshness
    assert outcome.result == ExecutionResult.REJECTED_VALIDATION
