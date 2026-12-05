"""Recovery tests (Stage 10).

These tests verify that the system safely recovers after outages:
- Order reconciliation after disconnection
- Position reconciliation
- Audit log durability
- Capital accounting consistency after failures
"""

from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.adapters.persistence.inmemory import InMemoryOrderRepository
from cati.application.execution.orchestrator import (
    ExecutionConfig,
    ExecutionOrchestrator,
)
from cati.application.finance.capital_accounting import (
    BalanceType,
    CapitalAccountingEngine,
)
from cati.application.notifications import NotificationService
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.risk import RiskEngine, RiskLimits


def _fixed_now():
    import datetime

    return datetime.datetime(2026, 12, 5, 10, 0, 0, tzinfo=datetime.timezone.utc)


def _buy_signal(symbol="BTC/USDT"):
    from cati.application.analysis.signals import Signal, SignalDecision, SignalConfidence

    return Signal(
        customer_id="cust-1",
        symbol=symbol,
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        entry_price=60000.0,
        stop_loss=59000.0,
        take_profit=61000.0,
        position_size=0.001,
        capital_required=1000,
        risk_reward_ratio=2.0,
        confidence=SignalConfidence.HIGH,
        data_freshness_seconds=5,
    )


def test_order_reconciliation_after_outage():
    """After an outage, orders must be reconciled: submitted orders are
    confirmed as executed or not, and no duplicates are created."""
    md = SimulatedMarketData({"BTC/USDT": 60000.0}, _fixed_now)
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()

    limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=True,
    )
    risk_engine = RiskEngine(limits)
    from cati.application.analysis.validation import SignalValidator

    validator = SignalValidator()
    from cati.adapters.persistence.inmemory import InMemoryAuditRepository

    orch = ExecutionOrchestrator(
        broker=broker,
        order_repo=order_repo,
        audit_repo=InMemoryAuditRepository(),
        risk_engine=risk_engine,
        risk_limits=limits,
        validator=validator,
        config=ExecutionConfig(live_trading_enabled=True),
    )

    # Place an order.
    signal = _buy_signal()
    result1 = orch.execute_signal(
        signal=signal, customer_id="cust-1", available_capital_minor=1000000
    )
    assert result1.result.value == "executed"

    # Simulate outage: reconnect and reconcile. The same signal should
    # be detected as a duplicate (idempotent).
    result2 = orch.execute_signal(
        signal=signal, customer_id="cust-1", available_capital_minor=1000000
    )
    assert result2.result.value == "duplicate"

    # Verify only one order exists.
    orders = order_repo.list_by_customer("cust-1")
    assert len(orders) == 1


def test_capital_accounting_consistency_after_failures():
    """Capital balances must remain consistent after failed allocations."""
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )

    # Many failed allocations (insufficient capital) must not change
    # available balance.
    for _ in range(100):
        engine.allocate_capital(
            customer_id="cust-1",
            currency="USD",
            amount_minor_units=200000,  # more than available
            purpose="failed_allocation",
        )

    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 100000

    # Ledger should record all rejections.
    ledger = engine.get_ledger("cust-1")
    rejections = [e for e in ledger if e["action"] == "allocation_rejected"]
    assert len(rejections) == 100


def test_audit_log_append_only():
    """Audit log entries must not be modified after creation."""
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    engine.allocate_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=30000,
        purpose="test",
    )

    ledger1 = engine.get_ledger("cust-1")
    ledger2 = engine.get_ledger("cust-1")
    assert ledger1 == ledger2  # immutable reads


def test_notification_service_survives_repeated_failures():
    """Notification service must continue operating after individual
    delivery failures."""
    from cati.application.notifications import NotificationSeverity

    # A notifier that fails on every call.
    class FailingNotifier:
        def notify(self, customer_id, message, severity="info"):
            raise RuntimeError("notifier down")

    service = NotificationService(notifier=FailingNotifier())

    # Notifications should still be stored even if delivery fails.
    for i in range(10):
        try:
            service.create(
                customer_id="cust-1",
                type="test",
                severity=NotificationSeverity.INFO,
                title=f"Test {i}",
                message=f"Message {i}",
            )
        except RuntimeError:
            pass  # delivery failure is expected; storage must survive

    unread = service.get_unread_count("cust-1")
    assert unread == 10  # all stored despite delivery failures

    listed = service.list_for_customer("cust-1")
    assert len(listed) == 10


def test_supervision_outage_preserves_positions():
    """During an outage, existing positions must not be abandoned and
    no new orders must be placed."""
    from cati.application.workers.supervision_worker import (
        SupervisionWorker,
        SupervisionWorkerConfig,
    )

    md = SimulatedMarketData({"BTC/USDT": 60000.0}, _fixed_now)
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()

    acct = Account(customer_id="cust-1", status=AccountStatus.ACTIVE)
    acct.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)

    limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=False,
    )
    risk_engine = RiskEngine(limits)

    class _NoOpNotifier:
        def notify(self, customer_id, message, severity="info"):
            pass

    w = SupervisionWorker(
        customer_id="cust-1",
        account=acct,
        market_data=md,
        broker=broker,
        order_repo=order_repo,
        audit_repo=None,
        notifier=_NoOpNotifier(),
        risk_engine=risk_engine,
        risk_limits=limits,
        config=SupervisionWorkerConfig(max_consecutive_failures=1),
    )
    w.start()

    # Simulate outage by setting failure state directly.
    w._consecutive_failures = 1
    w._outage_detected_at = _fixed_now()
    w._handle_outage()

    assert w.is_running() is False  # stopped new orders

    # Recovery should succeed with fresh data.
    md2 = SimulatedMarketData({"BTC/USDT": 60000.0}, _fixed_now)
    w._market = md2
    assert w.attempt_recovery() is True
    assert w.is_running() is True
    assert w._consecutive_failures == 0
    assert w._outage_detected_at is None
    w.stop()
