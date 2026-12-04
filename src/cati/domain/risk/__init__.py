"""Independent deterministic risk and authorization engine.

Requirement 6: an independent deterministic risk engine that no AI model may
override. It has final veto over every order. Fail-closed on uncertainty.

All symbols are defined in this module (no separate engine.py) to keep the
domain surface minimal and importable as `cati.domain.risk`.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class RiskVerdict(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"


class RiskRule(str, Enum):
    MAX_ORDER_SIZE = "max_order_size"
    MAX_DAILY_EXPOSURE = "max_daily_exposure"
    MAX_POSITION_CONCENTRATION = "max_position_concentration"
    MIN_BALANCE_REQUIRED = "min_balance_required"
    MARKET_DATA_STALE = "market_data_stale"
    BALANCE_UNKNOWN = "balance_unknown"
    AUTHORIZATION_DENIED = "authorization_denied"
    KILL_SWITCH_ACTIVE = "kill_switch_active"
    LIVE_TRADING_DISABLED = "live_trading_disabled"


@dataclass(frozen=True)
class RiskCheckResult:
    """Result of a single risk rule evaluation."""

    rule: RiskRule
    verdict: RiskVerdict
    reason: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RiskEngineVerdict:
    """Aggregate verdict from the risk engine.

    If ANY rule rejects, the order is rejected. The risk engine has final
    veto — no AI model may override this.
    """

    overall: RiskVerdict
    checks: tuple[RiskCheckResult, ...]
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def is_approved(self) -> bool:
        return self.overall == RiskVerdict.APPROVED

    @property
    def rejection_reasons(self) -> tuple[str, ...]:
        return tuple(c.reason for c in self.checks if c.verdict == RiskVerdict.REJECTED)


@dataclass(frozen=True)
class RiskLimits:
    """Deterministic risk limits for a customer.

    All limits are enforced server-side. AI models cannot modify these.
    """

    customer_id: str
    max_order_size_minor_units: int
    max_daily_exposure_minor_units: int
    max_position_concentration_percent: int  # 0-100
    min_balance_required_minor_units: int
    kill_switch_active: bool = False
    live_trading_enabled: bool = False

    def __post_init__(self) -> None:
        if not 0 <= self.max_position_concentration_percent <= 100:
            raise ValueError("max_position_concentration_percent must be 0-100")


class RiskEngine:
    """Independent deterministic risk engine.

    Methods are pure given their inputs (deterministic). No I/O.
    """

    def __init__(self, limits: RiskLimits) -> None:
        self.limits = limits

    def evaluate_order(
        self,
        *,
        order_quantity_minor_units: int,
        order_value_minor_units: int,
        instrument_symbol: str,
        position_quantity: int,
        available_balance_minor_units: int,
        daily_exposure_so_far_minor_units: int,
        portfolio_equity_minor_units: int,
        market_data_fresh_seconds: int | None,
        authorization_allowed: bool,
    ) -> RiskEngineVerdict:
        """Evaluate an order against all risk rules.

        Fail-closed: any uncertain or missing input causes rejection.
        """
        checks: list[RiskCheckResult] = []

        # 1. Live trading disabled (fail-closed by default)
        if not self.limits.live_trading_enabled:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.LIVE_TRADING_DISABLED,
                    verdict=RiskVerdict.REJECTED,
                    reason="live trading is disabled; simulation/paper trading only",
                    details={"live_trading_enabled": self.limits.live_trading_enabled},
                )
            )

        # 2. Kill switch
        if self.limits.kill_switch_active:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.KILL_SWITCH_ACTIVE,
                    verdict=RiskVerdict.REJECTED,
                    reason="kill switch is active for this customer",
                    details={"kill_switch_active": True},
                )
            )

        # 3. Authorization
        if not authorization_allowed:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.AUTHORIZATION_DENIED,
                    verdict=RiskVerdict.REJECTED,
                    reason="customer not authorized for this operation",
                    details={"authorization_allowed": False},
                )
            )

        # 4. Market data freshness (fail-closed if stale or unknown)
        if market_data_fresh_seconds is None:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.MARKET_DATA_STALE,
                    verdict=RiskVerdict.REJECTED,
                    reason="market data freshness unknown; fail-closed",
                    details={"market_data_fresh_seconds": None},
                )
            )
        elif market_data_fresh_seconds > 60:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.MARKET_DATA_STALE,
                    verdict=RiskVerdict.REJECTED,
                    reason=f"market data stale ({market_data_fresh_seconds}s > 60s); fail-closed",
                    details={"market_data_fresh_seconds": market_data_fresh_seconds},
                )
            )

        # 5. Balance known (fail-closed if unknown/insufficient data)
        if available_balance_minor_units < 0:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.BALANCE_UNKNOWN,
                    verdict=RiskVerdict.REJECTED,
                    reason="available balance unknown; fail-closed",
                    details={"available_balance_minor_units": available_balance_minor_units},
                )
            )

        # 6. Minimum balance required
        if available_balance_minor_units < self.limits.min_balance_required_minor_units:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.MIN_BALANCE_REQUIRED,
                    verdict=RiskVerdict.REJECTED,
                    reason=(
                        f"available balance {available_balance_minor_units} below minimum "
                        f"{self.limits.min_balance_required_minor_units}"
                    ),
                    details={
                        "available": available_balance_minor_units,
                        "required": self.limits.min_balance_required_minor_units,
                    },
                )
            )

        # 7. Max order size
        if order_value_minor_units > self.limits.max_order_size_minor_units:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.MAX_ORDER_SIZE,
                    verdict=RiskVerdict.REJECTED,
                    reason=(
                        f"order value {order_value_minor_units} exceeds max order size "
                        f"{self.limits.max_order_size_minor_units}"
                    ),
                    details={
                        "order_value": order_value_minor_units,
                        "max": self.limits.max_order_size_minor_units,
                    },
                )
            )

        # 8. Daily exposure
        projected_daily = daily_exposure_so_far_minor_units + order_value_minor_units
        if projected_daily > self.limits.max_daily_exposure_minor_units:
            checks.append(
                RiskCheckResult(
                    rule=RiskRule.MAX_DAILY_EXPOSURE,
                    verdict=RiskVerdict.REJECTED,
                    reason=(
                        f"projected daily exposure {projected_daily} exceeds max "
                        f"{self.limits.max_daily_exposure_minor_units}"
                    ),
                    details={
                        "projected": projected_daily,
                        "max": self.limits.max_daily_exposure_minor_units,
                    },
                )
            )

        # 9. Position concentration
        if portfolio_equity_minor_units > 0 and order_quantity_minor_units > 0:
            concentration_bps = (order_value_minor_units * 10000) // portfolio_equity_minor_units
            max_bps = self.limits.max_position_concentration_percent * 100
            if concentration_bps > max_bps:
                checks.append(
                    RiskCheckResult(
                        rule=RiskRule.MAX_POSITION_CONCENTRATION,
                        verdict=RiskVerdict.REJECTED,
                        reason=(
                            f"position concentration {concentration_bps / 100:.2f}% exceeds max "
                            f"{self.limits.max_position_concentration_percent}%"
                        ),
                        details={
                            "concentration_bps": concentration_bps,
                            "max_bps": max_bps,
                        },
                    )
                )

        rejected = [c for c in checks if c.verdict == RiskVerdict.REJECTED]
        overall = RiskVerdict.REJECTED if rejected else RiskVerdict.APPROVED

        return RiskEngineVerdict(
            overall=overall,
            checks=tuple(checks),
        )


__all__ = [
    "RiskCheckResult",
    "RiskEngine",
    "RiskEngineVerdict",
    "RiskLimits",
    "RiskRule",
    "RiskVerdict",
]
