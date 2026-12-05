"""Tests for the supervision worker (Stage 6)."""

from datetime import datetime, timezone
from decimal import Decimal

from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.adapters.persistence.inmemory import InMemoryAuditRepository, InMemoryOrderRepository
from cati.application.supervision.types import TradeQuota
from cati.application.workers.supervision_worker import (
    SupervisionWorker,
    SupervisionWorkerConfig,
)
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.risk import RiskEngine, RiskLimits


def _account() -> Account:
    acct = Account(customer_id="cust-1", status=AccountStatus.ACTIVE)
    acct.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    return acct


def _worker(**overrides):
    md = SimulatedMarketData(
        {"BTC/USDT": Decimal("60000.00")},
        lambda: datetime.now(timezone.utc),
    )
    broker = PaperBroker(md)
    order_repo = InMemoryOrderRepository()
    audit_repo = InMemoryAuditRepository()
    risk_limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=1000000,
        max_daily_exposure_minor_units=5000000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=False,
    )
    risk_engine = RiskEngine(risk_limits)
    config = overrides.pop("config", SupervisionWorkerConfig())
    return SupervisionWorker(
        customer_id="cust-1",
        account=_account(),
        market_data=md,
        broker=broker,
        order_repo=order_repo,
        audit_repo=audit_repo,
        notifier=None,
        risk_engine=risk_engine,
        risk_limits=risk_limits,
        quota=overrides.pop("quota", None),
        config=config,
    )


def test_worker_starts_and_stops() -> None:
    w = _worker()
    assert w.is_running() is False
    w.start()
    assert w.is_running() is True
    w.stop()
    assert w.is_running() is False


def test_worker_tick_no_positions_does_not_raise() -> None:
    w = _worker()
    w.start()
    w.tick()
    w.tick()
    w.stop()


def test_outage_sets_stopped_state() -> None:
    w = _worker(config=SupervisionWorkerConfig(max_consecutive_failures=1))
    w.start()
    # Manually force outage state.
    w._consecutive_failures = 1
    w._outage_detected_at = datetime.now(timezone.utc)
    w._handle_outage()
    assert w.is_running() is False  # outage stops new orders
    w.stop()


def test_attempt_recovery_resumes() -> None:
    w = _worker(config=SupervisionWorkerConfig(max_consecutive_failures=1))
    w.start()
    w._consecutive_failures = 1
    w._outage_detected_at = datetime.now(timezone.utc)
    w._handle_outage()
    assert w.is_running() is False
    recovered = w.attempt_recovery()
    assert recovered is True
    assert w.is_running() is True
    assert w._outage_detected_at is None
    assert w._consecutive_failures == 0
    w.stop()


def test_quota_plumbed_to_supervisor() -> None:
    quota = TradeQuota(
        customer_id="cust-1",
        max_simultaneous_open_positions=1,
    )
    w = _worker(quota=quota)
    allowed, _reason = w._supervisor.check_quota_capacity(
        current_open_positions=1,
        trades_today=0,
        trades_this_session=0,
        trades_during_offline=0,
    )
    assert allowed is False
    w.stop()
