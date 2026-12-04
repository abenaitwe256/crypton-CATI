"""Trading autonomy modes.

CATI supports four mutually exclusive autonomy modes. Each mode defines an
explicit capability set; the mode is enforced by the backend authorization
engine and the deterministic risk engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AutonomyMode(str, Enum):
    """The four trading autonomy modes."""

    AI_MARKET_OBSERVER = "ai_market_observer"
    AI_ASSISTED = "ai_assisted"
    SEMI_AUTONOMOUS = "semi_autonomous"
    FULLY_AUTONOMOUS = "fully_autonomous"


@dataclass(frozen=True)
class ModeCapabilities:
    """Explicit capabilities for an autonomy mode.

    All capabilities are backend-enforced. No capability may be exercised
    without passing the deterministic risk engine.
    """

    can_view_market_data: bool
    can_receive_ai_signals: bool
    can_place_manual_orders: bool
    can_approve_ai_orders: bool
    can_execute_ai_orders_without_approval: bool
    can_modify_profit_policy: bool
    can_withdraw: bool


# Capability matrix per mode. This is the single source of truth for what
# each mode may do. Live trading remains disabled by feature flag regardless.
MODE_CAPABILITIES: dict[AutonomyMode, ModeCapabilities] = {
    AutonomyMode.AI_MARKET_OBSERVER: ModeCapabilities(
        can_view_market_data=True,
        can_receive_ai_signals=True,
        can_place_manual_orders=False,
        can_approve_ai_orders=False,
        can_execute_ai_orders_without_approval=False,
        can_modify_profit_policy=False,
        can_withdraw=False,
    ),
    AutonomyMode.AI_ASSISTED: ModeCapabilities(
        can_view_market_data=True,
        can_receive_ai_signals=True,
        can_place_manual_orders=True,
        can_approve_ai_orders=True,
        can_execute_ai_orders_without_approval=False,
        can_modify_profit_policy=True,
        can_withdraw=False,
    ),
    AutonomyMode.SEMI_AUTONOMOUS: ModeCapabilities(
        can_view_market_data=True,
        can_receive_ai_signals=True,
        can_place_manual_orders=True,
        can_approve_ai_orders=True,
        can_execute_ai_orders_without_approval=False,
        can_modify_profit_policy=True,
        can_withdraw=False,
    ),
    AutonomyMode.FULLY_AUTONOMOUS: ModeCapabilities(
        can_view_market_data=True,
        can_receive_ai_signals=True,
        can_place_manual_orders=False,
        can_approve_ai_orders=False,
        can_execute_ai_orders_without_approval=True,
        can_modify_profit_policy=True,
        can_withdraw=False,
    ),
}


def capabilities_for(mode: AutonomyMode) -> ModeCapabilities:
    """Return the capabilities for a given autonomy mode."""
    if mode not in MODE_CAPABILITIES:
        raise ValueError(f"unknown autonomy mode: {mode}")
    return MODE_CAPABILITIES[mode]
