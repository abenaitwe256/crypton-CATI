"""Trade signals and discovered opportunities.

Requirement 5: high-precision signal generation and validation engine.
Every signal is a structured recommendation containing the fields needed
for execution, risk evaluation, and customer approval.

A signal may recommend NO_TRADE — the engine must never force transactions
merely to increase trade frequency. Signals are advisory only: the
deterministic risk engine has final veto.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from uuid import UUID, uuid4


class SignalDecision(str, Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    NO_TRADE = "no_trade"


class SignalConfidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class Signal:
    """A structured trade recommendation.

    Attributes:
        id: unique signal identifier.
        customer_id: the customer this signal is for (isolation boundary).
        symbol: trading pair (e.g. "BTC/USDT").
        exchange: the exchange venue.
        account_id: the connected exchange account.
        decision: buy, sell, hold, or no_trade.
        entry_price: recommended entry price (major units).
        entry_price_range: optional (low, high) entry range.
        stop_loss: stop-loss price (major units).
        take_profit: primary take-profit price.
        profit_targets: list of (price, percentage_of_position) tiers.
        trailing_stop: trailing-stop distance or None.
        position_size: quantity to trade (instrument minor units).
        capital_required: capital needed in minor units of quote currency.
        margin_requirement: margin required if leverage is used.
        leverage: leverage multiple (1.0 = no leverage).
        expected_holding_period: estimated hold duration in seconds.
        estimated_net_return: expected net return after fees/slippage.
        expected_downside: expected maximum adverse move.
        risk_reward_ratio: expected reward / expected risk.
        confidence: low/medium/high.
        probability_calibration: dict of outcome -> probability.
        data_freshness_seconds: age of the market data used.
        fees_estimated: estimated trading fees in minor units.
        slippage_estimated: estimated slippage in minor units.
        expires_at: when the signal expires.
        reasons: human-readable supporting reasons.
        risk_factors: uncertainty and risk factors.
        created_at: when the signal was generated.
    """

    customer_id: str
    symbol: str
    exchange: str
    account_id: str
    decision: SignalDecision
    entry_price: Decimal | None = None
    entry_price_range: tuple[Decimal, Decimal] | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    profit_targets: list[tuple[Decimal, Decimal]] = field(default_factory=list)
    trailing_stop: Decimal | None = None
    position_size: Decimal = Decimal("0")
    capital_required: Decimal = Decimal("0")
    margin_requirement: Decimal = Decimal("0")
    leverage: Decimal = Decimal("1.0")
    expected_holding_period_seconds: int = 0
    estimated_net_return: Decimal = Decimal("0")
    expected_downside: Decimal = Decimal("0")
    risk_reward_ratio: Decimal = Decimal("0")
    confidence: SignalConfidence = SignalConfidence.LOW
    probability_calibration: dict[str, Decimal] = field(default_factory=dict)
    data_freshness_seconds: int = 0
    fees_estimated: Decimal = Decimal("0")
    slippage_estimated: Decimal = Decimal("0")
    expires_at: datetime | None = None
    reasons: list[str] = field(default_factory=list)
    risk_factors: list[str] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_actionable(self) -> bool:
        """A signal is actionable only if it is BUY or SELL with positive size."""
        return self.decision in (SignalDecision.BUY, SignalDecision.SELL) and self.position_size > 0

    def is_fresh(self, max_age_seconds: int = 60) -> bool:
        if self.expires_at is not None and datetime.now(timezone.utc) > self.expires_at:
            return False
        if self.data_freshness_seconds is None:
            return False  # fail-closed: unknown freshness
        return self.data_freshness_seconds <= max_age_seconds

    def __repr__(self) -> str:
        return (
            f"Signal(id={self.id}, symbol={self.symbol}, "
            f"decision={self.decision.value}, confidence={self.confidence.value})"
        )


@dataclass(frozen=True)
class Opportunity:
    """A discovered trading opportunity, ranked by the discovery engine.

    Attributes:
        symbol: trading pair.
        asset_class: asset class (crypto_spot, etc.).
        exchange: venue where tradable.
        score: discovery score (0-100).
        expected_net_profitability: expected net profit after fees.
        confidence: confidence in the opportunity.
        liquidity_score: execution liquidity (0-100).
        execution_quality_score: expected fill quality (0-100).
        downside_risk_score: downside risk (0-100, higher = riskier).
        volatility: recent volatility estimate.
        reasons: supporting reasons.
        risk_factors: risk factors.
        data_freshness_seconds: age of underlying market data.
    """

    symbol: str
    asset_class: str
    exchange: str
    score: float
    expected_net_profitability: Decimal
    confidence: SignalConfidence
    liquidity_score: float
    execution_quality_score: float
    downside_risk_score: float
    volatility: Decimal
    reasons: list[str] = field(default_factory=list)
    risk_factors: list[str] = field(default_factory=list)
    data_freshness_seconds: int = 0

    def is_tradable(self, min_score: float = 50.0, max_downside: float = 70.0) -> bool:
        """Whether this opportunity passes basic quality gates."""
        return (
            self.score >= min_score
            and self.downside_risk_score <= max_downside
            and self.liquidity_score > 0
        )

    def __repr__(self) -> str:
        return f"Opportunity(symbol={self.symbol}, score={self.score:.1f})"
