"""Unit tests for the Money domain primitive."""

from decimal import Decimal

from cati.domain.money import Money, MoneyError


def test_from_decimal_and_to_decimal() -> None:
    m = Money.from_decimal(Decimal("10.25"), "USD")
    assert m.minor_units == 1025
    assert m.currency == "USD"
    assert m.to_decimal() == Decimal("10.25")


def test_currency_normalized_uppercase() -> None:
    m = Money(minor_units=100, currency="usd")
    assert m.currency == "USD"


def test_invalid_currency_raises() -> None:
    try:
        Money(minor_units=100, currency="US")
        assert False, "expected MoneyError"
    except MoneyError:
        pass


def test_add_same_currency() -> None:
    a = Money.from_decimal(Decimal("10.00"), "USD")
    b = Money.from_decimal(Decimal("5.50"), "USD")
    c = a + b
    assert c.minor_units == 1550
    assert c.currency == "USD"


def test_add_different_currency_raises() -> None:
    a = Money.from_decimal(Decimal("10.00"), "USD")
    b = Money.from_decimal(Decimal("5.00"), "EUR")
    try:
        _ = a + b
        assert False, "expected MoneyError"
    except MoneyError:
        pass


def test_subtract() -> None:
    a = Money.from_decimal(Decimal("10.00"), "USD")
    b = Money.from_decimal(Decimal("3.00"), "USD")
    c = a - b
    assert c.minor_units == 700


def test_multiply_by_decimal() -> None:
    m = Money.from_decimal(Decimal("10.00"), "USD")
    result = m * Decimal("1.5")
    assert result.minor_units == 1500


def test_comparisons() -> None:
    a = Money.from_decimal(Decimal("10.00"), "USD")
    b = Money.from_decimal(Decimal("5.00"), "USD")
    assert a > b
    assert b < a
    assert a >= b
    assert b <= a


def test_is_positive_zero_negative() -> None:
    assert Money.from_decimal(Decimal("1.00"), "USD").is_positive()
    assert Money(minor_units=0, currency="USD").is_zero()
    assert Money(minor_units=-100, currency="USD").is_negative()


def test_negative_amount_allowed() -> None:
    # Negative amounts are allowed internally (e.g. for short positions),
    # but balances enforce non-negative at that layer.
    m = Money(minor_units=-500, currency="USD")
    assert m.is_negative()
