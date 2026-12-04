"""Deterministic simulated market data adapter.

Used for paper trading, backtesting, and local development. Never used for
live execution. All values are deterministic given a symbol and seed, so
tests are reproducible. Fail-closed: unknown symbols and stale data are
rejected.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal


class SimulatedMarketDataError(ValueError):
    """Raised when simulated market data cannot be served."""


@dataclass(frozen=True)
class SimulatedQuote:
    symbol: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    timestamp: datetime


@dataclass(frozen=True)
class SimulatedOrderBook:
    symbol: str
    bids: list[tuple[Decimal, Decimal]]
    asks: list[tuple[Decimal, Decimal]]
    timestamp: datetime


class SimulatedMarketData:
    """In-memory simulated market data.

    Parameters:
        seed: per-symbol base price map, e.g. {"BTC/USDT": Decimal("60000.00")}.
        now: injectable clock returning the current time.
    """

    def __init__(self, seed: dict[str, Decimal], now) -> None:
        self._seed = {s: Decimal(v) for s, v in seed.items()}
        self._now = now
        self._stale_symbols: set[str] = set()

    def get_quote(self, symbol: str) -> SimulatedQuote:
        if not self.is_fresh(symbol):
            raise SimulatedMarketDataError(f"market data unavailable or stale: {symbol}")
        base = self._base_price(symbol)
        if base is None:
            raise SimulatedMarketDataError(f"unknown symbol: {symbol}")
        spread = base * Decimal("0.0005")  # 0.05% spread
        bid = base - spread / 2
        ask = base + spread / 2
        ts = self._now()
        return SimulatedQuote(
            symbol=symbol,
            bid=bid,
            ask=ask,
            last=base,
            timestamp=ts,
        )

    def get_order_book(self, symbol: str) -> SimulatedOrderBook:
        if not self.is_fresh(symbol):
            raise SimulatedMarketDataError(f"market data unavailable or stale: {symbol}")
        base = self._base_price(symbol)
        if base is None:
            raise SimulatedMarketDataError(f"unknown symbol: {symbol}")
        ts = self._now()
        bids = [
            (base * Decimal("0.999"), Decimal("1.0")),
            (base * Decimal("0.998"), Decimal("2.0")),
            (base * Decimal("0.997"), Decimal("3.0")),
        ]
        asks = [
            (base * Decimal("1.001"), Decimal("1.0")),
            (base * Decimal("1.002"), Decimal("2.0")),
            (base * Decimal("1.003"), Decimal("3.0")),
        ]
        return SimulatedOrderBook(
            symbol=symbol,
            bids=bids,
            asks=asks,
            timestamp=ts,
        )

    def get_historical(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[tuple[datetime, Decimal, Decimal, Decimal, Decimal]]:
        """Return (timestamp, open, high, low, close) bars.

        Deterministic flat line at the base price — suitable for
        backtesting scaffolds, not real market behavior.
        """
        base = self._base_price(symbol)
        bars: list[tuple[datetime, Decimal, Decimal, Decimal, Decimal]] = []
        current = start
        step = timedelta(minutes=1)
        while current <= end:
            bars.append((current, base, base, base, base))
            current += step
        return bars

    def is_fresh(self, symbol: str, max_age_seconds: int = 60) -> bool:
        if symbol in self._stale_symbols:
            return False
        base = self._base_price(symbol)
        if base is None:
            return False
        # Simulated data is always "fresh" at generation time.
        return True

    def mark_stale(self, symbol: str) -> None:
        """Test helper: force a symbol to appear stale (fail-closed)."""
        self._stale_symbols.add(symbol)

    def _base_price(self, symbol: str) -> Decimal | None:
        return self._seed.get(symbol.upper())
