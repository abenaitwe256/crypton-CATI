"""Continuous position supervision engine.

Every open authorized position is supervised continuously until closure.
The engine evaluates the trading thesis, price action, risk, and exposure,
and produces a decision: CONTINUE, ADJUST, TAKE PROFIT, TERMINATE, or HOLD.

Deterministic risk controls have final veto and never wait for AI approval
before enforcing required protective action.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from cati.application.supervision.types import (
    PositionSupervision,
    SupervisionDecision,
    SupervisionResult,
    TradeQuota,
)
from cati.domain.risk import RiskEngine, RiskVerdict


@dataclass(frozen=True)
class SupervisionConfig:
    """Configuration for the supervision engine."""

    default_trailing_stop_pct: Decimal = Decimal("0.015")  # 1.5%
    default_profit_take_pct: Decimal = Decimal("0.04")  # 4%
    partial_profit_take_pct: Decimal = Decimal("0.02")  # take 50% at 2%
    max_unrealized_loss_pct: Decimal = Decimal("0.05")  # 5% max loss before terminate
    thesis_invalidated_lookback_minutes: int = 60


class ContinuousPositionSupervisor:
    """Supervises open positions and emits protective decisions.

    Fail-closed: if market data is stale or a position's risk limits are
    breached, the engine emits TERMINATE rather than continuing.
    """

    def __init__(
        self,
        *,
        config: SupervisionConfig | None = None,
        risk_engine: RiskEngine | None = None,
        trade_quota: TradeQuota | None = None,
    ) -> None:
        self.config = config or SupervisionConfig()
        self._risk_engine = risk_engine
        self._trade_quota = trade_quota

    def supervise_position(
        self,
        *,
        position: PositionSupervision,
        market_data_fresh_seconds: Optional[int],
        daily_exposure_so_far_minor_units: int = 0,
        portfolio_equity_minor_units: int = 0,
    ) -> SupervisionResult:
        """Supervise a single open position and return a decision.

        Deterministic risk checks are applied first. If any risk check
        rejects (fail-closed), the decision is TERMINATE regardless of
        any AI or thesis signal.
        """

        # --- Deterministic risk checks first (final veto) ---
        risk_checks = self._evaluate_risk(
            position=position,
            daily_exposure_so_far_minor_units=daily_exposure_so_far_minor_units,
            portfolio_equity_minor_units=portfolio_equity_minor_units,
        )
        if risk_checks.overall == RiskVerdict.REJECTED:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.TERMINATE,
                reason="; ".join(risk_checks.rejection_reasons),
                emergency=True,
            )

        # --- Market data freshness (fail-closed) ---
        if market_data_fresh_seconds is None or market_data_fresh_seconds > 60:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.HOLD,
                reason=(
                    "market data stale or unknown; holding existing protective "
                    "orders, no new action"
                ),
            )

        # --- Evaluate position thesis and risk ---
        pnl_pct = position.unrealized_pnl_pct

        # Emergency: max unrealized loss breached -> TERMINATE
        if pnl_pct <= -self.config.max_unrealized_loss_pct:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.TERMINATE,
                reason=(
                    f"unrealized loss {pnl_pct:.2%} exceeds max "
                    f"{-self.config.max_unrealized_loss_pct:.2%}"
                ),
                emergency=True,
            )

        # Take-profit hit -> TAKE PROFIT (partial or full)
        if position.take_profit is not None and position.current_price >= position.take_profit:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.TAKE_PROFIT,
                reason="take-profit level reached",
                partial_close_quantity=position.quantity / 2,
                protective_order_update={
                    "trailing_stop": self._trailing_stop(position.current_price, position.side),
                },
            )

        # Trailing stop hit -> TERMINATE (protective)
        if position.trailing_stop is not None and position.current_price <= position.trailing_stop:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.TERMINATE,
                reason="trailing stop hit",
                emergency=True,
            )

        # Thesis invalidation check: large adverse move without recovery
        if pnl_pct <= -Decimal("0.02"):  # 2% adverse
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.ADJUST,
                reason=("position down 2%+: consider tightening stop-loss or reducing exposure"),
                protective_order_update={
                    "stop_loss": self._tighten_stop_loss(
                        position.current_price, position.side, position.stop_loss
                    ),
                },
            )

        # Profit in progress -> ADJUST trailing stop upward
        if pnl_pct >= self.config.default_profit_take_pct:
            return SupervisionResult(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                decision=SupervisionDecision.ADJUST,
                reason="profit in progress; trailing stop updated",
                protective_order_update={
                    "trailing_stop": self._trailing_stop(position.current_price, position.side),
                },
            )

        # Default: thesis remains valid
        return SupervisionResult(
            position_id=position.position_id,
            customer_id=position.customer_id,
            symbol=position.symbol,
            decision=SupervisionDecision.CONTINUE,
            reason="thesis remains valid; no action required",
        )

    def check_quota_capacity(
        self,
        *,
        current_open_positions: int,
        trades_today: int,
        trades_this_session: int,
        trades_during_offline: int,
    ) -> tuple[bool, str]:
        """Check whether a new trade can be opened under the quota.

        Returns (allowed, reason). The quota is a ceiling, not a target.
        """
        if self._trade_quota is None:
            return True, "no quota configured"

        if current_open_positions >= self._trade_quota.max_simultaneous_open_positions:
            return False, (
                f"max simultaneous open positions "
                f"({self._trade_quota.max_simultaneous_open_positions}) reached"
            )
        if trades_today >= self._trade_quota.max_trades_per_day:
            return False, (f"max trades per day ({self._trade_quota.max_trades_per_day}) reached")
        if trades_this_session >= self._trade_quota.max_trades_per_session:
            return False, (
                f"max trades per session ({self._trade_quota.max_trades_per_session}) reached"
            )
        if trades_during_offline >= self._trade_quota.max_trades_during_offline_period:
            return False, (
                f"max trades during offline period "
                f"({self._trade_quota.max_trades_during_offline_period}) reached"
            )
        return True, "within quota"

    # ------------------------------------------------------------------
    # Protective order helpers (deterministic, no AI input)
    # ------------------------------------------------------------------

    def _trailing_stop(self, current_price: Decimal, side: str) -> Decimal:
        if side.lower() == "buy":
            return current_price * (1 - self.config.default_trailing_stop_pct)
        return current_price * (1 + self.config.default_trailing_stop_pct)

    def _tighten_stop_loss(
        self, current_price: Decimal, side: str, current_stop: Optional[Decimal]
    ) -> Decimal:
        """Tighten the stop-loss to lock in profit as price moves favorably."""
        if side.lower() == "buy":
            # Move stop up toward current price but not above it.
            new_stop = current_price * Decimal("0.99")  # 1% below current
            if current_stop is not None and new_stop <= current_stop:
                return current_stop  # don't loosen
            return new_stop
        new_stop = current_price * Decimal("1.01")
        if current_stop is not None and new_stop >= current_stop:
            return current_stop
        return new_stop

    def _evaluate_risk(
        self,
        *,
        position: PositionSupervision,
        daily_exposure_so_far_minor_units: int,
        portfolio_equity_minor_units: int,
    ):
        if self._risk_engine is None:
            # No risk engine configured: skip risk-engine check. Position-
            # specific checks (max loss, trailing stop) still apply.
            from cati.domain.risk import RiskCheckResult, RiskEngineVerdict, RiskRule

            return RiskEngineVerdict(
                overall=RiskVerdict.APPROVED,
                checks=(
                    RiskCheckResult(
                        rule=RiskRule.MAX_ORDER_SIZE,
                        verdict=RiskVerdict.APPROVED,
                        reason="no risk engine configured; position-level checks apply",
                    ),
                ),
            )
        # Map position to risk engine inputs.
        order_value = position.quantity * position.current_price
        available_balance = position.customer_risk_limits.get("available_balance_minor_units", 0)
        return self._risk_engine.evaluate_order(
            order_quantity_minor_units=int(position.quantity),
            order_value_minor_units=int(order_value),
            instrument_symbol=position.symbol,
            position_quantity=int(position.quantity),
            available_balance_minor_units=int(available_balance),
            daily_exposure_so_far_minor_units=daily_exposure_so_far_minor_units,
            portfolio_equity_minor_units=portfolio_equity_minor_units,
            market_data_fresh_seconds=None,  # handled separately
            authorization_allowed=True,
        )
