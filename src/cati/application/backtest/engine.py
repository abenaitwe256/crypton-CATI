"""Backtesting engine.

Deterministic replay of trading signals against historical market data.
Produces a trade log and equity curve for strategy evaluation. Results are
simulation only and do not predict future performance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_DOWN, Decimal
from typing import Optional

from cati.application.analysis.signals import Signal, SignalDecision


@dataclass(frozen=True)
class BacktestTrade:
    """A single simulated trade from the backtest."""

    entry_time: datetime
    exit_time: Optional[datetime]
    symbol: str
    side: str
    entry_price: Decimal
    exit_price: Optional[Decimal]
    size: Decimal
    pnl_minor: Decimal
    fees_minor: Decimal
    net_pnl_minor: Decimal
    exit_reason: Optional[str] = None  # "stop_loss", "take_profit", "time_exit", "signal"


@dataclass(frozen=True)
class BacktestConfig:
    """Configuration for a backtest run."""

    initial_capital_minor: int = 1000000  # 10,000.00 in minor units
    fee_rate: Decimal = Decimal("0.001")  # 0.1% per side
    slippage_rate: Decimal = Decimal("0.0005")  # 0.05% per side
    max_position_pct: Decimal = Decimal("0.10")  # 10% of capital per trade


@dataclass
class BacktestResult:
    """Result of a backtest run."""

    config: BacktestConfig
    trades: list[BacktestTrade] = field(default_factory=list)
    equity_curve: list[tuple[datetime, Decimal]] = field(default_factory=list)
    starting_capital_minor: int = 0
    ending_capital_minor: int = 0

    @property
    def total_trades(self) -> int:
        return len(self.trades)

    @property
    def winning_trades(self) -> int:
        return sum(1 for t in self.trades if t.net_pnl_minor > 0)

    @property
    def losing_trades(self) -> int:
        return sum(1 for t in self.trades if t.net_pnl_minor < 0)

    @property
    def win_rate(self) -> Decimal:
        if self.total_trades == 0:
            return Decimal("0")
        return Decimal(self.winning_trades) / Decimal(self.total_trades) * Decimal("100")

    @property
    def total_pnl_minor(self) -> Decimal:
        return sum((t.net_pnl_minor for t in self.trades), Decimal("0"))

    @property
    def net_return_pct(self) -> Decimal:
        if self.starting_capital_minor <= 0:
            return Decimal("0")
        return Decimal(self.total_pnl_minor) / Decimal(self.starting_capital_minor) * Decimal("100")

    @property
    def gross_profit_minor(self) -> Decimal:
        return sum(
            (t.net_pnl_minor for t in self.trades if t.net_pnl_minor > 0),
            Decimal("0"),
        )

    @property
    def gross_loss_minor(self) -> Decimal:
        return sum(
            (t.net_pnl_minor for t in self.trades if t.net_pnl_minor < 0),
            Decimal("0"),
        )

    @property
    def profit_factor(self) -> Decimal:
        gross_loss = abs(self.gross_loss_minor)
        if gross_loss == 0:
            return Decimal("0") if self.gross_profit_minor == 0 else Decimal("999999")
        return self.gross_profit_minor / gross_loss

    @property
    def expectancy_minor(self) -> Decimal:
        if self.total_trades == 0:
            return Decimal("0")
        return self.total_pnl_minor / Decimal(self.total_trades)

    @property
    def max_drawdown_minor(self) -> Decimal:
        """Maximum drawdown from equity curve peak."""
        peak = Decimal("0")
        max_dd = Decimal("0")
        running = Decimal(self.starting_capital_minor)
        for _, equity in self.equity_curve:
            running = equity
            if running > peak:
                peak = running
            dd = peak - running
            if dd > max_dd:
                max_dd = dd
        return max_dd

    @property
    def max_drawdown_pct(self) -> Decimal:
        if self.starting_capital_minor <= 0:
            return Decimal("0")
        return self.max_drawdown_minor / Decimal(self.starting_capital_minor) * Decimal("100")


class BacktestEngine:
    """Replays signals against historical price data.

    The engine is deterministic: given the same signals and price bars,
    it always produces the same result.
    """

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()

    def run(
        self,
        *,
        signals: list[Signal],
        price_bars: dict[str, list[tuple[datetime, Decimal, Decimal, Decimal, Decimal]]],
    ) -> BacktestResult:
        """Run a backtest.

        Args:
            signals: list of signals to replay (should be sorted by time).
            price_bars: mapping of symbol -> list of (timestamp, open,
                high, low, close, volume) bars.

        Returns:
            A BacktestResult with trades, equity curve, and metrics.
        """
        result = BacktestResult(
            config=self.config,
            starting_capital_minor=self.config.initial_capital_minor,
            ending_capital_minor=self.config.initial_capital_minor,
        )

        capital = Decimal(self.config.initial_capital_minor)
        equity = capital

        # Sort signals by creation time for deterministic replay.
        ordered = sorted(signals, key=lambda s: s.created_at)

        for signal in ordered:
            if signal.decision != SignalDecision.BUY:
                continue  # backtest only BUY signals for simplicity

            bars = price_bars.get(signal.symbol, [])
            if not bars:
                continue

            # Find the first bar at or after signal creation.
            entry_bar = None
            for bar in bars:
                if bar[0] >= signal.created_at:
                    entry_bar = bar
                    break
            if entry_bar is None:
                continue

            entry_price = entry_bar[3]  # close
            if entry_price <= 0:
                continue

            # Position size: max_position_pct of capital.
            position_value = capital * self.config.max_position_pct
            size = (position_value / entry_price).quantize(
                Decimal("0.00000001"), rounding=ROUND_DOWN
            )
            if size <= 0:
                continue

            # Fees on entry.
            entry_fees = position_value * self.config.fee_rate

            # Simulate exit: use stop-loss or take-profit if reached in
            # subsequent bars, otherwise exit at the last bar.
            exit_price = None
            exit_time = None
            exit_reason = "time_exit"

            stop_loss = signal.stop_loss
            take_profit = signal.take_profit

            for bar in bars[bars.index(entry_bar) + 1 :]:
                high = bar[2]
                low = bar[3]
                bar_time = bar[0]

                if stop_loss is not None and low <= stop_loss:
                    exit_price = stop_loss
                    exit_time = bar_time
                    exit_reason = "stop_loss"
                    break
                if take_profit is not None and high >= take_profit:
                    exit_price = take_profit
                    exit_time = bar_time
                    exit_reason = "take_profit"
                    break

            if exit_price is None:
                # Exit at last bar close.
                exit_price = bars[-1][4]
                exit_time = bars[-1][0]
                exit_reason = "time_exit"

            # P&L calculation.
            gross_pnl = (exit_price - entry_price) * size
            exit_fees = (exit_price * size) * self.config.fee_rate
            total_fees = entry_fees + exit_fees
            slippage = position_value * self.config.slippage_rate * Decimal("2")
            net_pnl = gross_pnl - total_fees - slippage

            capital += net_pnl
            equity = capital

            trade = BacktestTrade(
                entry_time=signal.created_at,
                exit_time=exit_time,
                symbol=signal.symbol,
                side="buy",
                entry_price=entry_price,
                exit_price=exit_price,
                size=size,
                pnl_minor=gross_pnl,
                fees_minor=total_fees,
                net_pnl_minor=net_pnl,
                exit_reason=exit_reason,
            )
            result.trades.append(trade)
            result.equity_curve.append((exit_time or signal.created_at, equity))

        result.ending_capital_minor = int(capital)
        return result
