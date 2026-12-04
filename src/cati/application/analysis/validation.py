"""Signal validation.

Validates generated signals against quality, economic, and deterministic
risk thresholds before they are eligible for execution. A signal that
fails validation is rejected — never silently modified.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import ClassVar

from cati.application.analysis.signals import Signal


@dataclass(frozen=True)
class ValidationConfig:
    """Thresholds for signal validation."""

    max_data_age_seconds: int = 60
    min_risk_reward_ratio: float = 0.0
    max_position_pct_of_capital: float = 20.0  # never risk >20% per trade
    require_stop_loss: bool = True
    require_take_profit: bool = True
    min_confidence: str = "low"  # "low", "medium", or "high"


@dataclass(frozen=True)
class ValidationResult:
    """Result of validating a signal."""

    valid: bool
    reasons: list[str] = field(default_factory=list)
    rejected_reasons: list[str] = field(default_factory=list)


class SignalValidator:
    """Validates signals before they reach the risk engine.

    Checks:
    - Signal is actionable (BUY/SELL with positive size).
    - Data is fresh (not stale).
    - Stop-loss and take-profit are present (configurable).
    - Position size does not exceed capital percentage limits.
    - Risk/reward ratio meets minimum.
    - Signal is not expired.
    - Confidence meets minimum level.
    """

    _CONFIDENCE_ORDER: ClassVar[dict[str, int]] = {"low": 0, "medium": 1, "high": 2}

    def __init__(self, config: ValidationConfig | None = None) -> None:
        self.config = config or ValidationConfig()

    def validate(
        self,
        *,
        signal: Signal,
        available_capital_minor: int = 0,
    ) -> ValidationResult:
        """Validate a signal. Returns valid=True only if all checks pass."""
        rejected: list[str] = []

        # NO_TRADE signals are not actionable — they are valid as "no action".
        if signal.decision.value == "no_trade":
            return ValidationResult(valid=True, reasons=["no trade recommended"])

        # --- Actionability ---
        if not signal.is_actionable():
            rejected.append("signal is not actionable (no BUY/SELL with positive size)")

        # --- Data freshness ---
        if not signal.is_fresh(max_age_seconds=self.config.max_data_age_seconds):
            rejected.append(f"signal data stale or expired (age={signal.data_freshness_seconds}s)")

        # --- Expiration ---
        if signal.expires_at is not None:
            if datetime.now(timezone.utc) > signal.expires_at:
                rejected.append("signal has expired")

        # --- Stop-loss / take-profit presence ---
        if self.config.require_stop_loss and signal.stop_loss is None:
            rejected.append("stop-loss is required but missing")
        if self.config.require_take_profit and signal.take_profit is None:
            rejected.append("take-profit is required but missing")

        # --- Position size vs capital ---
        available = Decimal(available_capital_minor) / Decimal("100")
        if available > 0 and signal.capital_required > 0:
            pct = float(signal.capital_required / available * 100)
            if pct > self.config.max_position_pct_of_capital:
                rejected.append(
                    f"position uses {pct:.1f}% of capital, exceeds "
                    f"{self.config.max_position_pct_of_capital}% limit"
                )

        # --- Risk/reward ratio ---
        if signal.risk_reward_ratio > 0:
            if float(signal.risk_reward_ratio) < self.config.min_risk_reward_ratio:
                rejected.append(
                    f"risk/reward {signal.risk_reward_ratio:.2f} below minimum "
                    f"{self.config.min_risk_reward_ratio}"
                )

        # --- Confidence gate ---
        required_level = self.config.min_confidence
        signal_level = signal.confidence.value
        if self._CONFIDENCE_ORDER.get(signal_level, 0) < self._CONFIDENCE_ORDER.get(
            required_level, 0
        ):
            rejected.append(f"confidence {signal_level} below required {required_level}")

        valid = len(rejected) == 0
        return ValidationResult(
            valid=valid,
            reasons=["signal passed validation"] if valid else [],
            rejected_reasons=rejected,
        )
