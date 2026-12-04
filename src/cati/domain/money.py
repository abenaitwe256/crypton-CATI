"""Money domain primitives.

Pure domain logic: zero I/O, no framework imports.
Amounts are integer minor units (e.g. cents/satoshis) to avoid floating-point error.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


class MoneyError(ValueError):
    """Raised when a money operation is invalid."""


@dataclass(frozen=True)
class Money:
    """An immutable monetary amount in minor units of a currency.

    Attributes:
        minor_units: integer amount in the currency's minor unit
            (e.g. cents for USD, satoshis for BTC).
        currency: ISO-4217 currency code (uppercase, 3 letters).
    """

    minor_units: int
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.minor_units, int):
            raise MoneyError("minor_units must be an integer")
        currency = self.currency.strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise MoneyError("currency must be a 3-letter ISO-4217 code")
        object.__setattr__(self, "currency", currency)

    @classmethod
    def from_decimal(cls, amount: Decimal, currency: str) -> "Money":
        """Create Money from a Decimal, rounding half-up to minor units."""
        currency = currency.strip().upper()
        scaled = (amount * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return cls(minor_units=int(scaled), currency=currency)

    def to_decimal(self) -> Decimal:
        """Convert back to Decimal major units."""
        return Decimal(self.minor_units) / Decimal(100)

    def __add__(self, other: "Money") -> "Money":
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise MoneyError(f"cannot add {other.currency} to {self.currency}: currency mismatch")
        return Money(minor_units=self.minor_units + other.minor_units, currency=self.currency)

    def __sub__(self, other: "Money") -> "Money":
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise MoneyError(
                f"cannot subtract {other.currency} from {self.currency}: currency mismatch"
            )
        return Money(minor_units=self.minor_units - other.minor_units, currency=self.currency)

    def __mul__(self, factor: Decimal) -> "Money":
        scaled = (Decimal(self.minor_units) * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return Money(minor_units=int(scaled), currency=self.currency)

    def __rmul__(self, factor: Decimal) -> "Money":
        return self.__mul__(factor)

    def __neg__(self) -> "Money":
        return Money(minor_units=-self.minor_units, currency=self.currency)

    def __lt__(self, other: "Money") -> bool:
        if self.currency != other.currency:
            raise MoneyError("cannot compare different currencies")
        return self.minor_units < other.minor_units

    def __le__(self, other: "Money") -> bool:
        if self.currency != other.currency:
            raise MoneyError("cannot compare different currencies")
        return self.minor_units <= other.minor_units

    def __gt__(self, other: "Money") -> bool:
        if self.currency != other.currency:
            raise MoneyError("cannot compare different currencies")
        return self.minor_units > other.minor_units

    def __ge__(self, other: "Money") -> bool:
        if self.currency != other.currency:
            raise MoneyError("cannot compare different currencies")
        return self.minor_units >= other.minor_units

    def is_positive(self) -> bool:
        return self.minor_units > 0

    def is_zero(self) -> bool:
        return self.minor_units == 0

    def is_negative(self) -> bool:
        return self.minor_units < 0

    def __str__(self) -> str:
        return f"{self.to_decimal():.2f} {self.currency}"

    def __repr__(self) -> str:
        return f"Money(minor_units={self.minor_units}, currency='{self.currency}')"
