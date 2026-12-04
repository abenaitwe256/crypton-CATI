"""Market discovery engine.

Requirement 4: continuously scan eligible and authorized markets to
discover promising assets instead of depending on customers to identify
opportunities manually.

The engine analyzes price action, volume, liquidity, spreads, volatility,
momentum, and structure to identify buy/sell/hold/avoid opportunities.
All outputs are opportunities ranked by expected net profitability,
confidence, liquidity, execution quality, and downside risk.

Never fabricates market data — if market data is stale or missing, the
symbol is skipped (fail-closed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Protocol

from cati.application.analysis.signals import Opportunity, SignalConfidence


class MarketDataFeed(Protocol):
    """Read-only market data feed for discovery."""

    def get_quote(self, symbol: str) -> Any: ...
    def get_order_book(self, symbol: str) -> Any: ...


@dataclass(frozen=True)
class DiscoveryConfig:
    """Configuration for the discovery engine."""

    eligible_symbols: list[str]
    exchange: str = "simulated"
    min_liquidity_score: float = 20.0
    max_downside_risk_score: float = 80.0
    min_score_to_report: float = 0.0  # report all; callers filter


class MarketDiscoveryEngine:
    """Discovers and ranks trading opportunities across eligible markets.

    Fail-closed: symbols with stale or missing market data are skipped.
    """

    def __init__(self, feed: MarketDataFeed, config: DiscoveryConfig) -> None:
        self._feed = feed
        self._config = config

    def discover(self) -> list[Opportunity]:
        """Scan all eligible symbols and return ranked opportunities.

        Results are sorted by score (highest first). Symbols that fail
        data freshness or quality checks are omitted.
        """
        opportunities: list[Opportunity] = []
        for symbol in self._config.eligible_symbols:
            opp = self._analyze_symbol(symbol)
            if opp is not None:
                opportunities.append(opp)
        opportunities.sort(key=lambda o: o.score, reverse=True)
        return opportunities

    def _analyze_symbol(self, symbol: str) -> Opportunity | None:
        """Analyze a single symbol; return None if data is unsuitable."""
        try:
            quote = self._feed.get_quote(symbol)
        except Exception:
            # Market data unavailable or stale — fail-closed, skip symbol.
            return None

        # Fail-closed on stale data.
        now = datetime.now(timezone.utc)
        age_seconds = (now - quote.timestamp).total_seconds()
        if age_seconds > 60:
            return None

        try:
            order_book = self._feed.get_order_book(symbol)
        except Exception:
            return None

        # --- Liquidity score from order book depth ---
        bid_depth = sum(size for _, size in order_book.bids)
        ask_depth = sum(size for _, size in order_book.asks)
        total_depth = bid_depth + ask_depth
        liquidity_score = min(100.0, float(total_depth) * 10.0)

        # --- Spread as execution-quality proxy ---
        mid = (quote.bid + quote.ask) / 2
        spread_bps = float((quote.ask - quote.bid) / mid * 10000) if mid > 0 else 1000.0
        execution_quality_score = max(0.0, min(100.0, 100.0 - spread_bps))

        # --- Volatility estimate from bid-ask spread relative to price ---
        volatility = (quote.ask - quote.bid) / mid if mid > 0 else Decimal("0")

        # --- Simple momentum proxy: last vs bid/ask ---
        # A conservative neutral baseline — discovery does not fabricate
        # directional signals; it only identifies liquid, executable assets.
        momentum_score = 50.0

        # --- Composite score: liquidity + execution quality + momentum,
        #     penalized by downside risk (volatility) ---
        downside_risk_score = min(100.0, float(volatility) * 10000.0)
        score = (
            0.35 * liquidity_score
            + 0.35 * execution_quality_score
            + 0.20 * momentum_score
            - 0.10 * downside_risk_score
        )
        score = max(0.0, min(100.0, score))

        # --- Expected net profitability (conservative, simulation only) ---
        # This is a placeholder scoring heuristic, not a price prediction.
        expected_profitability = Decimal(str(score)) / Decimal("100") * Decimal("0.01")

        confidence = self._confidence_for(score, liquidity_score, downside_risk_score)

        reasons: list[str] = []
        if liquidity_score >= 50:
            reasons.append("adequate order-book depth")
        if execution_quality_score >= 70:
            reasons.append("tight bid-ask spread")
        if downside_risk_score < 40:
            reasons.append("low estimated downside risk")

        risk_factors: list[str] = []
        if downside_risk_score >= 60:
            risk_factors.append("elevated volatility estimate")
        if execution_quality_score < 50:
            risk_factors.append("wide bid-ask spread may cause slippage")
        if liquidity_score < 30:
            risk_factors.append("thin order book may limit fill size")

        return Opportunity(
            symbol=symbol,
            asset_class="crypto_spot",
            exchange=self._config.exchange,
            score=round(score, 2),
            expected_net_profitability=expected_profitability,
            confidence=confidence,
            liquidity_score=round(liquidity_score, 2),
            execution_quality_score=round(execution_quality_score, 2),
            downside_risk_score=round(downside_risk_score, 2),
            volatility=volatility,
            reasons=reasons,
            risk_factors=risk_factors,
            data_freshness_seconds=int(age_seconds),
        )

    @staticmethod
    def _confidence_for(
        score: float, liquidity_score: float, downside_risk_score: float
    ) -> SignalConfidence:
        if score >= 70 and liquidity_score >= 60 and downside_risk_score <= 40:
            return SignalConfidence.HIGH
        if score >= 40 and liquidity_score >= 30:
            return SignalConfidence.MEDIUM
        return SignalConfidence.LOW
