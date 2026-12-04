"""Customer-selectable profit handling.

Requirement 3: reinvestment, protected reserve, withdrawal availability, or
custom combinations. Enforced server-side only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ProfitHandling(str, Enum):
    """Profit handling options."""

    REINVEST = "reinvest"
    PROTECTED_RESERVE = "protected_reserve"
    WITHDRAWABLE = "withdrawable"
    CUSTOM = "custom"


@dataclass(frozen=True)
class ProfitPolicy:
    """How realized profits are handled for a customer account.

    Attributes:
        handling: the selected profit handling mode.
        reinvest_percentage: fraction (0-100) of realized profit to reinvest.
        reserve_percentage: fraction (0-100) to place in protected reserve.
        withdrawable_percentage: fraction (0-100) available for withdrawal.

    For CUSTOM, the three percentages must sum to 100. For REINVEST,
    reinvest_percentage=100. For PROTECTED_RESERVE, reserve_percentage=100.
    For WITHDRAWABLE, withdrawable_percentage=100.
    """

    handling: ProfitHandling
    reinvest_percentage: int = 0
    reserve_percentage: int = 0
    withdrawable_percentage: int = 0

    def __post_init__(self) -> None:
        for name, value in (
            ("reinvest_percentage", self.reinvest_percentage),
            ("reserve_percentage", self.reserve_percentage),
            ("withdrawable_percentage", self.withdrawable_percentage),
        ):
            if not isinstance(value, int) or value < 0 or value > 100:
                raise ValueError(f"{name} must be an integer between 0 and 100")
        total = self.reinvest_percentage + self.reserve_percentage + self.withdrawable_percentage
        if self.handling == ProfitHandling.REINVEST:
            object.__setattr__(self, "reinvest_percentage", 100)
            object.__setattr__(self, "reserve_percentage", 0)
            object.__setattr__(self, "withdrawable_percentage", 0)
        elif self.handling == ProfitHandling.PROTECTED_RESERVE:
            object.__setattr__(self, "reinvest_percentage", 0)
            object.__setattr__(self, "reserve_percentage", 100)
            object.__setattr__(self, "withdrawable_percentage", 0)
        elif self.handling == ProfitHandling.WITHDRAWABLE:
            object.__setattr__(self, "reinvest_percentage", 0)
            object.__setattr__(self, "reserve_percentage", 0)
            object.__setattr__(self, "withdrawable_percentage", 100)
        elif self.handling == ProfitHandling.CUSTOM:
            if total != 100:
                raise ValueError("custom profit policy percentages must sum to 100")

    def allocate(self, profit_minor_units: int) -> dict[str, int]:
        """Split a realized profit (in minor units) into reinvest/reserve/withdrawable."""
        reinvest = (profit_minor_units * self.reinvest_percentage) // 100
        reserve = (profit_minor_units * self.reserve_percentage) // 100
        withdrawable = profit_minor_units - reinvest - reserve
        return {
            "reinvest": reinvest,
            "reserve": reserve,
            "withdrawable": withdrawable,
        }

    def __repr__(self) -> str:
        return (
            f"ProfitPolicy(handling={self.handling.value}, "
            f"reinvest={self.reinvest_percentage}%, "
            f"reserve={self.reserve_percentage}%, "
            f"withdrawable={self.withdrawable_percentage}%)"
        )
