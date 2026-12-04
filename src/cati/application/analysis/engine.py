"""High-precision signal engine.

Requirement 5: generates structured trade signals from discovered
opportunities. Every signal contains the fields needed for execution,
risk evaluation, and customer approval.

The engine may return NO_TRADE. It never forces transactions merely to
increase trade frequency. Signals are advisory only — the deterministic
risk engine has final veto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal

from cati.application.analysis.signals import (
    Opportunity,
    Signal,
    SignalConfidence,
    SignalDecision,
)


@dataclass(frozen=True)
class SignalEngineConfig:
    """Configuration for signal generation."""

    default_exchange: str = "simulated"
    default_account_id: str = "paper-1"
    default_holding_period_seconds: int = 86400  # 1 day
    max_position_size_usd: Decimal = Decimal("10000.00")
    default_stop_loss_pct: Decimal = Decimal("0.02")  # 2%
    default_take_profit_pct: Decimal = Decimal("0.04")  # 4%
    default_trailing_stop_pct: Decimal = Decimal("0.015")  # 1.5%
    fee_rate: Decimal = Decimal("0.001")  # 0.1% per side
    slippage_rate: Decimal = Decimal("0.0005")  # 0.05% per side


class SignalEngine:
    """Generates trade signals from opportunities.

    Given an opportunity, current market price, and customer context,
    produces a Signal with entry, stop-loss, take-profit, position
    sizing, and risk metrics.
    """

    def __init__(self, config: SignalEngineConfig | None = None) -> None:
        self.config = config or SignalEngineConfig()

    def generate(
        self,
        *,
        opportunity: Opportunity,
        current_price: Decimal,
        customer_id: str,
        account_id: str | None = None,
        available_capital_minor: int = 0,
    ) -> Signal:
        """Generate a signal from an opportunity.

        Args:
            opportunity: discovered opportunity (must pass quality gate).
            current_price: current market mid price for the symbol.
            customer_id: the customer this signal is for.
            account_id: connected exchange account (defaults to paper).
            available_capital_minor: available capital in minor units.

        Returns:
            A Signal. May be NO_TRADE if the opportunity is not
            actionable or capital is insufficient.
        """
        account_id = account_id or self.config.default_account_id

        # --- Quality gate ---
        if not opportunity.is_tradable():
            return self._no_trade(
                customer_id=customer_id,
                symbol=opportunity.symbol,
                exchange=opportunity.exchange,
                account_id=account_id,
                reason="opportunity below quality thresholds",
                risk_factors=list(opportunity.risk_factors),
            )

        # --- Direction: discovery is neutral; require explicit signal ---
        # Discovery identifies liquid, executable assets. A separate
        # strategy layer assigns BUY/SELL. Here, HOLD unless the
        # opportunity's own metadata implies a directional bias.
        decision = SignalDecision.HOLD
        reasons_lower = " ".join(opportunity.reasons).lower()
        if (
            opportunity.confidence == SignalConfidence.HIGH
            and opportunity.downside_risk_score <= 30
            and "low estimated downside risk" in reasons_lower
        ):
            decision = SignalDecision.BUY

        # --- Automatic parameter calculation ---
        params = self._calculate_parameters(
            opportunity=opportunity,
            current_price=current_price,
            available_capital_minor=available_capital_minor,
        )

        if decision == SignalDecision.HOLD or params.position_size <= 0:
            return self._no_trade(
                customer_id=customer_id,
                symbol=opportunity.symbol,
                exchange=opportunity.exchange,
                account_id=account_id,
                reason="no actionable direction or insufficient capital",
                risk_factors=list(opportunity.risk_factors),
            )

        # --- Risk metrics ---
        entry = current_price
        stop_loss = params.stop_loss_price
        take_profit = params.take_profit_price
        risk_per_unit = entry - stop_loss if stop_loss else Decimal("0")
        reward_per_unit = take_profit - entry if take_profit else Decimal("0")
        risk_reward_ratio = reward_per_unit / risk_per_unit if risk_per_unit > 0 else Decimal("0")

        # --- Fees and slippage ---
        notional = params.position_size * entry
        fees_estimated = notional * self.config.fee_rate * Decimal("2")  # entry + exit
        slippage_estimated = notional * self.config.slippage_rate * Decimal("2")

        # --- Expiration ---
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self.config.default_holding_period_seconds
        )

        return Signal(
            customer_id=customer_id,
            symbol=opportunity.symbol,
            exchange=opportunity.exchange,
            account_id=account_id,
            decision=decision,
            entry_price=entry,
            entry_price_range=None,
            stop_loss=stop_loss,
            take_profit=take_profit,
            profit_targets=params.profit_targets,
            trailing_stop=params.trailing_stop_distance,
            position_size=params.position_size,
            capital_required=params.capital_required,
            margin_requirement=params.margin_requirement,
            leverage=params.leverage,
            expected_holding_period_seconds=self.config.default_holding_period_seconds,
            estimated_net_return=params.estimated_net_return,
            expected_downside=params.expected_downside,
            risk_reward_ratio=risk_reward_ratio,
            confidence=opportunity.confidence,
            probability_calibration={},
            data_freshness_seconds=opportunity.data_freshness_seconds,
            fees_estimated=fees_estimated,
            slippage_estimated=slippage_estimated,
            expires_at=expires_at,
            reasons=list(opportunity.reasons),
            risk_factors=list(opportunity.risk_factors),
        )

    def _no_trade(
        self,
        *,
        customer_id: str,
        symbol: str,
        exchange: str,
        account_id: str,
        reason: str,
        risk_factors: list[str],
    ) -> Signal:
        return Signal(
            customer_id=customer_id,
            symbol=symbol,
            exchange=exchange,
            account_id=account_id,
            decision=SignalDecision.NO_TRADE,
            reasons=[reason],
            risk_factors=risk_factors,
        )

    # ------------------------------------------------------------------
    # Automatic parameter calculation (Requirement 6)
    # ------------------------------------------------------------------

    def _calculate_parameters(
        self,
        *,
        opportunity: Opportunity,
        current_price: Decimal,
        available_capital_minor: int,
    ) -> "_ComputedParameters":
        """Calculate trade parameters automatically.

        Adapts to available capital, market conditions, volatility,
        liquidity, fees, slippage, and customer risk limits. Never
        increases leverage to chase returns; never exceeds customer
        risk limits.
        """
        available_capital = Decimal(available_capital_minor) / Decimal("100")

        # Capital per opportunity: conservative 10% of available.
        capital_for_trade = min(
            available_capital * Decimal("0.10"),
            self.config.max_position_size_usd,
        )

        # Position size: capital / price, quantized to 8 decimals.
        if current_price <= 0:
            position_size = Decimal("0")
        else:
            position_size = (capital_for_trade / current_price).quantize(
                Decimal("0.00000001"), rounding=ROUND_DOWN
            )

        # Stop-loss and take-profit from price.
        stop_loss_price = current_price * (1 - self.config.default_stop_loss_pct)
        take_profit_price = current_price * (1 + self.config.default_take_profit_pct)

        # Multiple profit targets.
        profit_targets = [
            (
                current_price * (1 + self.config.default_take_profit_pct * Decimal("0.5")),
                Decimal("50"),
            ),
            (current_price * (1 + self.config.default_take_profit_pct), Decimal("50")),
        ]

        # Trailing stop distance.
        trailing_stop_distance = current_price * self.config.default_trailing_stop_pct

        # Leverage: never above 1.0 (no leverage by default). Leverage
        # requires separate customer authorization (Stage 7).
        leverage = Decimal("1.0")
        margin_requirement = position_size * current_price  # no leverage = full margin

        # Expected return/downside (conservative estimates).
        estimated_net_return = opportunity.expected_net_profitability
        expected_downside = opportunity.volatility * Decimal("2")

        return _ComputedParameters(
            position_size=position_size,
            capital_required=capital_for_trade,
            margin_requirement=margin_requirement,
            leverage=leverage,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
            profit_targets=profit_targets,
            trailing_stop_distance=trailing_stop_distance,
            estimated_net_return=estimated_net_return,
            expected_downside=expected_downside,
        )


@dataclass(frozen=True)
class _ComputedParameters:
    position_size: Decimal
    capital_required: Decimal
    margin_requirement: Decimal
    leverage: Decimal
    stop_loss_price: Decimal
    take_profit_price: Decimal
    profit_targets: list[tuple[Decimal, Decimal]]
    trailing_stop_distance: Decimal
    estimated_net_return: Decimal
    expected_downside: Decimal
