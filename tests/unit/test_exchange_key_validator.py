"""Tests for exchange API key validation (Stage 7).

Security invariants:
- Withdrawal-enabled keys are rejected.
- Only read/trade-only keys are accepted.
- Margin/futures require separate authorization.
"""

from cati.adapters.exchanges.provider import (
    ExchangeKeyValidator,
    ExchangeProvider,
    ProviderCapability,
)


def test_withdrawal_enabled_key_rejected() -> None:
    validator = ExchangeKeyValidator()
    result = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": True,
            "can_trade": True,
            "can_read": True,
        },
    )
    assert result.valid is False
    assert result.has_withdrawal_permission is True
    assert "withdrawal" in result.reason.lower()


def test_read_trade_only_key_accepted() -> None:
    validator = ExchangeKeyValidator()
    result = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    assert result.valid is True
    assert result.has_withdrawal_permission is False
    assert ProviderCapability.SPOT_TRADING in result.permitted_capabilities


def test_key_without_trade_permission_rejected() -> None:
    validator = ExchangeKeyValidator()
    result = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": False,
            "can_trade": False,
            "can_read": True,
        },
    )
    assert result.valid is False


def test_key_without_read_permission_rejected() -> None:
    validator = ExchangeKeyValidator()
    result = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": False,
        },
    )
    assert result.valid is False


def test_margin_capability_requires_explicit_authorization() -> None:
    validator = ExchangeKeyValidator()
    # Without can_margin, margin capability is NOT granted.
    result = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
            "can_margin": False,
        },
    )
    assert result.valid is True
    assert ProviderCapability.MARGIN_TRADING not in result.permitted_capabilities

    # With can_margin, margin IS granted (separate authorization).
    result2 = validator.validate(
        provider=ExchangeProvider.BINANCE,
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
            "can_margin": True,
        },
    )
    assert result2.valid is True
    assert ProviderCapability.MARGIN_TRADING in result2.permitted_capabilities
