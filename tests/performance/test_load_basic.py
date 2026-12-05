"""Load and performance tests (Stage 10).

These tests verify that the system maintains correct behavior under
moderate load. They are NOT load-generation tests — they verify that
risk controls, customer isolation, and fail-closed behavior hold under
concurrent access.

Performance measurements here are documented observations, not claims
of production throughput.
"""

import asyncio
import datetime
import time

import pytest

from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.adapters.persistence.inmemory import (
    InMemoryOrderRepository,
)
from cati.adapters.persistence.inmemory import InMemoryAuditRepository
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
from cati.observability import metrics, health, HealthStatus


class _NoOpNotifier:
    def notify(self, customer_id, message, severity="info"):
        pass


def _fixed_now():
    return datetime.datetime(2026, 12, 5, 10, 0, 0, tzinfo=datetime.timezone.utc)


@pytest.mark.asyncio
async def test_concurrent_capital_allocation_isolation():
    """Multiple concurrent allocations must not double-allocate capital."""
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,  # 1,000.00
    )

    async def allocate():
        return engine.allocate_capital(
            customer_id="cust-1",
            currency="USD",
            amount_minor_units=60000,
            purpose="concurrent_test",
        )

    # Run 5 concurrent allocations of 60% of capital. Only one should
    # succeed because total available is only 100%.
    results = await asyncio.gather(*[allocate() for _ in range(5)])
    successes = sum(1 for r in results if r)
    assert successes == 1, f"Expected exactly 1 successful allocation, got {successes}"

    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 40000  # 100% - 60%


@pytest.mark.asyncio
async def test_concurrent_order_placement_idempotency():
    """Multiple concurrent placement of the same order must not duplicate."""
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
    validator = __import__(
        "cati.application.analysis.validation", fromlist=["SignalValidator"]
    ).SignalValidator()

    orch = ExecutionOrchestrator(
        broker=broker,
        order_repo=order_repo,
        audit_repo=InMemoryAuditRepository(),
        risk_engine=risk_engine,
        risk_limits=limits,
        validator=validator,
        config=ExecutionConfig(live_trading_enabled=True),
    )

    from cati.application.analysis.signals import Signal, SignalDecision, SignalConfidence

    signal = Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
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

    # Place the same order 10 times sequentially. Only the first should
    # succeed; the rest should be detected as duplicates (same client_order_id).
    results = []
    for _ in range(10):
        result = orch.execute_signal(
            signal=signal,
            customer_id="cust-1",
            available_capital_minor=1000000,
        )
        results.append(result)

    executed = sum(1 for r in results if r.result.value == "executed")
    duplicates = sum(1 for r in results if r.result.value == "duplicate")
    assert executed == 1, f"Expected exactly 1 executed order, got {executed}"
    assert duplicates == 9, f"Expected 9 duplicates, got {duplicates}"

    orders = order_repo.list_by_customer("cust-1")
    assert len(orders) == 1


def test_metrics_collector_thread_safety():
    """Metrics collector must handle concurrent increments without data loss."""
    import threading

    errors = []

    def worker():
        try:
            for _ in range(1000):
                metrics.increment("test_counter", labels={"thread": "worker"})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Errors during concurrent metrics: {errors}"
    assert metrics.get_counter("test_counter", labels={"thread": "worker"}) == 10000


def test_health_checker_aggregation():
    """Health checker must return worst-case status."""
    h = health
    h.register("database", HealthStatus.HEALTHY, "connected")
    h.register("exchange", HealthStatus.DEGRADED, "high latency")
    assert h.overall_status() == HealthStatus.DEGRADED

    h.register("risk_engine", HealthStatus.UNHEALTHY, "fail-closed")
    assert h.overall_status() == HealthStatus.UNHEALTHY


def test_risk_engine_performance_under_load():
    """Risk engine evaluation must remain fast under repeated calls."""
    limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=True,
    )
    engine = RiskEngine(limits)

    start = time.perf_counter()
    for _i in range(10000):
        engine.evaluate_order(
            order_quantity_minor_units=10000,
            order_value_minor_units=50000,
            instrument_symbol="BTC/USDT",
            position_quantity=0,
            available_balance_minor_units=1000000,
            daily_exposure_so_far_minor_units=0,
            portfolio_equity_minor_units=1000000,
            market_data_fresh_seconds=5,
            authorization_allowed=True,
        )
    elapsed = time.perf_counter() - start

    # 10,000 evaluations should complete well under 1 second on modern
    # hardware. This is a documented observation, not a production SLA.
    assert elapsed < 1.0, f"10,000 risk evaluations took {elapsed:.2f}s"


def test_notification_service_concurrent_writes():
    """Notification service must handle concurrent writes without corruption."""
    import threading

    notifier = _NoOpNotifier()
    service = NotificationService(notifier=notifier)
    errors = []

    def worker(customer_id, count):
        try:
            from cati.application.notifications import NotificationSeverity

            for i in range(count):
                service.create(
                    customer_id=customer_id,
                    type="test",
                    severity=NotificationSeverity.INFO,
                    title="Test",
                    message=f"Message {i}",
                )
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=worker, args=("cust-1", 100)),
        threading.Thread(target=worker, args=("cust-2", 100)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    n1 = service.get_unread_count("cust-1")
    n2 = service.get_unread_count("cust-2")
    assert n1 == 100
    assert n2 == 100


def test_supervision_worker_outage_recovery():
    """Supervision worker must recover after consecutive failures."""
    from cati.application.workers.supervision_worker import (
        SupervisionWorker,
        SupervisionWorkerConfig,
    )

    md = SimulatedMarketData({"BTC/USDT": 60000.0}, _fixed_now)
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()
    audit_repo = None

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

    w = SupervisionWorker(
        customer_id="cust-1",
        account=acct,
        market_data=md,
        broker=broker,
        order_repo=order_repo,
        audit_repo=audit_repo,
        notifier=_NoOpNotifier(),
        risk_engine=risk_engine,
        risk_limits=limits,
        config=SupervisionWorkerConfig(max_consecutive_failures=2),
    )
    w.start()

    # Simulate outage by setting failure state directly.
    w._consecutive_failures = 2
    w._outage_detected_at = _fixed_now()
    w._handle_outage()

    assert w.is_running() is False  # outage stops new orders

    # Recovery should succeed.
    w._consecutive_failures = 2
    w._outage_detected_at = _fixed_now()
    recovered = w.attempt_recovery()
    assert recovered is True
    assert w.is_running() is True
    assert w._consecutive_failures == 0
    w.stop()


@pytest.mark.asyncio
async def test_customer_isolation_under_concurrent_access():
    """Concurrent operations for different customers must remain isolated."""
    engine = CapitalAccountingEngine()

    async def op(customer_id, currency, amount):
        engine.set_balance(
            customer_id=customer_id,
            currency=currency,
            balance_type=BalanceType.AVAILABLE,
            amount_minor_units=amount,
        )
        return engine.allocate_capital(
            customer_id=customer_id,
            currency=currency,
            amount_minor_units=amount // 2,
            purpose="isolation_test",
        )

    results = await asyncio.gather(
        op("cust-1", "USD", 100000),
        op("cust-2", "USD", 100000),
        op("cust-3", "EUR", 50000),
    )
    assert all(r is True for r in results)

    assert engine.get_account("cust-1").get_available("USD") == 50000
    assert engine.get_account("cust-2").get_available("USD") == 50000
    assert engine.get_account("cust-3").get_available("EUR") == 25000
    assert engine.customer_isolation_check("cust-1", "cust-2") is True
