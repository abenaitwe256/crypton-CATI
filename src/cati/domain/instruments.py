"""Trading instruments domain model.

Pure domain logic: zero I/O, no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AssetClass(str, Enum):
    """Supported asset classes.

    CATI begins with crypto spot. Other asset classes require separately
    approved integrations (see docs/integrations/exchanges.md).
    """

    CRYPTO_SPOT = "crypto_spot"


class InstrumentType(str, Enum):
    SPOT = "spot"


@dataclass(frozen=True)
class Instrument:
    """A tradable instrument.

    Attributes:
        symbol: exchange-specific symbol (e.g. "BTC/USDT").
        asset_class: the asset class this instrument belongs to.
        instrument_type: spot, future, option, etc.
        base_currency: the asset being traded (e.g. "BTC").
        quote_currency: the pricing currency (e.g. "USDT").
        is_tradable: whether new orders may be placed for this instrument.
    """

    symbol: str
    asset_class: AssetClass
    instrument_type: InstrumentType
    base_currency: str
    quote_currency: str
    is_tradable: bool = True

    @classmethod
    def crypto_spot(
        cls, symbol: str, base_currency: str, quote_currency: str, is_tradable: bool = True
    ) -> "Instrument":
        return cls(
            symbol=symbol,
            asset_class=AssetClass.CRYPTO_SPOT,
            instrument_type=InstrumentType.SPOT,
            base_currency=base_currency.upper(),
            quote_currency=quote_currency.upper(),
            is_tradable=is_tradable,
        )

    def is_crypto_spot(self) -> bool:
        return self.asset_class == AssetClass.CRYPTO_SPOT

    def __repr__(self) -> str:
        return f"Instrument(symbol='{self.symbol}', asset_class={self.asset_class.value})"
