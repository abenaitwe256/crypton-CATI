"""Tests for the continuous position supervision engine (Stage 6)."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from cati.application.supervision.engine import (
    ContinuousPositionSupervisor,
)
from cati.application.supervision.types import (
    PositionState,
    PositionSupervision,
    SupervisionDecision,
    TradeQuota,
)
from cati.domain.risk import RiskEngine, RiskLimits


def _position(
    pnl_pct: Decimal = Decimal("0.01"),
    current_price: Decimal = Decimal("60000.00"),
    entry_price: Decimal = Decimal("60000.00"),
    stop_loss: Decimal | None = Decimal("59000.00"),
    take_profit: Decimal | None = Decimal("61000.00"),
    trailing_stop: Decimal | None = Decimal("59100.00"),
) -> PositionSupervision:
    return PositionSupervision(
        position_id=uuid4(),
        customer_id="cust-1",
        symbol="BTC/USDT",
        side="buy",
        quantity=Decimal("0.001"),
        entry_price=entry_price,
        current_price=current_price,
        unrealized_pnl=(current_price - entry_price) * Decimal("0.001"),
        unrealized_pnl_pct=pnl_pct,
        stop_loss=stop_loss,
        take_profit=take_profit,
        trailing_stop=trailing_stop,
        state=PositionState.OPEN,
        last_supervised_at=datetime.now(timezone.utc),
        customer_risk_limits={"available_balance_minor_units": 1000000},
    )


def test_continue_when_thesis_valid() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position(pnl_pct=Decimal("0.01"))
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.CONTINUE


def test_terminate_on_max_unrealized_loss() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position(pnl_pct=Decimal("-0.06"))  # -6% > -5% max
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.TERMINATE
    assert result.emergency is True


def test_take_profit_when_hit() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position(
        current_price=Decimal("61000.00"),
        entry_price=Decimal("60000.00"),
        pnl_pct=Decimal("0.0167"),
        take_profit=Decimal("61000.00"),
    )
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.TAKE_PROFIT


def test_terminate_on_trailing_stop() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position(
        current_price=Decimal("59000.00"),
        entry_price=Decimal("60000.00"),
        pnl_pct=Decimal("-0.0167"),
        trailing_stop=Decimal("59500.00"),
    )
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.TERMINATE


def test_hold_on_stale_market_data() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position()
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=None,
    )
    assert result.decision == SupervisionDecision.HOLD


def test_adjust_on_adverse_move() -> None:
    supervisor = ContinuousPositionSupervisor()
    position = _position(pnl_pct=Decimal("-0.025"))
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.ADJUST


def test_risk_engine_veto_terminates() -> None:
    """Deterministic risk engine has final veto over supervision."""
    limits = RiskLimits(
        customer_id="cust-1",
        max_order_size_minor_units=100000,
        max_daily_exposure_minor_units=500000,
        max_position_concentration_percent=20,
        min_balance_required_minor_units=1000,
        live_trading_enabled=False,  # fail-closed
    )
    risk_engine = RiskEngine(limits)
    supervisor = ContinuousPositionSupervisor(risk_engine=risk_engine)
    position = _position()
    result = supervisor.supervise_position(
        position=position,
        market_data_fresh_seconds=5,
    )
    assert result.decision == SupervisionDecision.TERMINATE
    assert result.emergency is True


def test_quota_blocks_new_positions() -> None:
    quota = TradeQuota(
        customer_id="cust-1",
        max_simultaneous_open_positions=1,
        max_trades_per_day=20,
    )
    supervisor = ContinuousPositionSupervisor(trade_quota=quota)
    allowed, _reason = supervisor.check_quota_capacity(
        current_open_positions=1,
        trades_today=0,
        trades_this_session=0,
        trades_during_offline=0,
    )
    assert allowed is False
    assert "max simultaneous open positions" in _reason


def test_quota_allows_within_limits() -> None:
    quota = TradeQuota(
        customer_id="cust-1",
        max_simultaneous_open_positions=5,
        max_trades_per_day=20,
    )
    supervisor = ContinuousPositionSupervisor(trade_quota=quota)
    allowed, _reason = supervisor.check_quota_capacity(
        current_open_positions=2,
        trades_today=3,
        trades_this_session=3,
        trades_during_offline=0,
    )
    assert allowed is True
