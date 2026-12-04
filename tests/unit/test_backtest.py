"""Tests for the backtesting engine (Stage 5)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from cati.application.backtest.engine import BacktestEngine
from cati.application.analysis.signals import (
    Signal,
    SignalDecision,
)


def _price_bars(
    base_time: datetime, start_price: Decimal, n: int = 30, trend: Decimal = Decimal("100")
) -> list:
    """Generate (time, open, high, low, close, volume) bars with an upward trend."""
    bars = []
    price = start_price
    for i in range(n):
        t = base_time + timedelta(minutes=i)
        open_ = price
        close = price + trend
        high = close + Decimal("50")
        low = open_ - Decimal("50")
        bars.append((t, open_, high, low, close, Decimal("100")))
        price = close
    return bars


def _signal(
    symbol: str = "BTC/USDT",
    offset_minutes: int = 0,
    stop_loss: Decimal | None = None,
    take_profit: Decimal | None = None,
) -> Signal:
    base = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    return Signal(
        customer_id="cust-1",
        symbol=symbol,
        exchange="simulated",
        account_id="acc-1",
        decision=SignalDecision.BUY,
        entry_price=Decimal("60000.00"),
        stop_loss=stop_loss,
        take_profit=take_profit,
        position_size=Decimal("0.001"),
        capital_required=Decimal("500.00"),
        created_at=base + timedelta(minutes=offset_minutes),
    )


def test_backtest_profitable_trade() -> None:
    base = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    # Price goes up: buy at 60000, take profit at 61000 reached.
    bars = _price_bars(base, Decimal("60000.00"), n=30, trend=Decimal("100"))
    engine = BacktestEngine()
    result = engine.run(
        signals=[_signal(take_profit=Decimal("61000.00"))],
        price_bars={"BTC/USDT": bars},
    )
    assert result.total_trades == 1
    trade = result.trades[0]
    assert trade.exit_reason == "take_profit"
    assert trade.net_pnl_minor > 0


def test_backtest_stop_loss() -> None:
    base = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    # Flat price below stop loss: stop loss at 59000 hit immediately.
    bars = _price_bars(base, Decimal("58000.00"), n=30, trend=Decimal("0"))
    engine = BacktestEngine()
    result = engine.run(
        signals=[_signal(stop_loss=Decimal("59000.00"))],
        price_bars={"BTC/USDT": bars},
    )
    assert result.total_trades == 1


def test_backtest_no_signals() -> None:
    engine = BacktestEngine()
    result = engine.run(signals=[], price_bars={})
    assert result.total_trades == 0
    assert result.win_rate == Decimal("0")
    assert result.ending_capital_minor == result.starting_capital_minor


def test_backtest_win_rate_and_metrics() -> None:
    base = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    bars = _price_bars(base, Decimal("60000.00"), n=30, trend=Decimal("100"))
    engine = BacktestEngine()
    result = engine.run(
        signals=[_signal(take_profit=Decimal("61000.00"))],
        price_bars={"BTC/USDT": bars},
    )
    assert result.total_trades >= 1
    assert result.ending_capital_minor != result.starting_capital_minor
    assert result.profit_factor >= 0
    assert result.max_drawdown_pct >= 0
