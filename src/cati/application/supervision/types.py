"""Supervision types and decision model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from uuid import UUID


class SupervisionDecision(str, Enum):
    """Decisions the supervision engine can produce for an open position."""

    CONTINUE = "continue"  # thesis remains valid, no action
    ADJUST = "adjust"  # adjust protective orders or exposure within authorization
    TAKE_PROFIT = "take_profit"  # close part or all of the position
    TERMINATE = "terminate"  # exit when thesis invalidated or risk breached
    HOLD = "hold"  # avoid unnecessary action when evidence inconclusive


class PositionState(str, Enum):
    OPEN = "open"
    PARTIALLY_CLOSED = "partially_closed"
    CLOSING = "closing"
    CLOSED = "closed"
    TERMINATED = "terminated"


@dataclass(frozen=True)
class PositionSupervision:
    """Snapshot of a position under supervision."""

    position_id: UUID
    customer_id: str
    symbol: str
    side: str
    quantity: Decimal
    entry_price: Decimal
    current_price: Decimal
    unrealized_pnl: Decimal
    unrealized_pnl_pct: Decimal
    stop_loss: Decimal | None
    take_profit: Decimal | None
    trailing_stop: Decimal | None
    state: PositionState
    last_supervised_at: datetime
    customer_risk_limits: dict


@dataclass(frozen=True)
class SupervisionResult:
    """Result of supervising a single position."""

    position_id: UUID
    customer_id: str
    symbol: str
    decision: SupervisionDecision
    reason: str
    protective_order_update: dict | None = None  # stop-loss / take-profit adjustments
    partial_close_quantity: Decimal | None = None
    emergency: bool = False  # true when deterministic risk forces immediate action
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class TradeQuota:
    """Configurable trade quota and position-limit policy.

    A quota is a ceiling, not a target. CATI must never force trades to
    reach it.
    """

    customer_id: str
    max_simultaneous_open_positions: int = 5
    max_trades_per_day: int = 20
    max_trades_per_session: int = 20
    max_trades_during_offline_period: int = 20
    max_daily_exposure_minor_units: int = 500000
    max_position_concentration_percent: int = 20
    per_position_max_capital_minor_units: int = 100000

    def __post_init__(self) -> None:
        if self.max_trades_per_day < 0:
            raise ValueError("max_trades_per_day cannot be negative")
        if self.max_simultaneous_open_positions < 0:
            raise ValueError("max_simultaneous_open_positions cannot be negative")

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
        if current_open_positions >= self.max_simultaneous_open_positions:
            return False, (
                f"max simultaneous open positions ({self.max_simultaneous_open_positions}) reached"
            )
        if trades_today >= self.max_trades_per_day:
            return False, (f"max trades per day ({self.max_trades_per_day}) reached")
        if trades_this_session >= self.max_trades_per_session:
            return False, (f"max trades per session ({self.max_trades_per_session}) reached")
        if trades_during_offline >= self.max_trades_during_offline_period:
            return False, (
                f"max trades during offline period "
                f"({self.max_trades_during_offline_period}) reached"
            )
        return True, "within quota"
