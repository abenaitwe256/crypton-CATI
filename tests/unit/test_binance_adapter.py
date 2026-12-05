"""Tests for the simulated Binance adapter (Stage 7).

No real API calls are made. No real secrets are used. This is a simulated
provider that mirrors the Binance interface for paper trading and
provider-contract verification.
"""

import asyncio

from cati.adapters.exchanges.binance import SimulatedBinanceAdapter
from cati.adapters.exchanges.provider import (
    ExchangeProvider,
)


def _run(coro):
    return asyncio.run(coro)


def test_adapter_provider_is_binance() -> None:
    adapter = SimulatedBinanceAdapter()
    assert adapter.provider == ExchangeProvider.BINANCE


def test_register_connection_withdrawal_key_rejected() -> None:
    adapter = SimulatedBinanceAdapter()
    result = adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": True,
            "can_trade": True,
            "can_read": True,
        },
    )
    assert result.valid is False
    assert "withdrawal" in result.reason.lower()
    # No connection should have been created.
    assert "cust-1" not in adapter._connections


def test_register_connection_read_trade_only_accepted() -> None:
    adapter = SimulatedBinanceAdapter()
    result = adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    assert result.valid is True
    assert "cust-1" in adapter._connections


def test_unknown_key_validation_rejected() -> None:
    adapter = SimulatedBinanceAdapter()
    result = _run(adapter.validate_key_permissions(api_key_id="unknown-key"))
    assert result.valid is False
    assert result.reason == "unknown API key ID"


def test_set_and_get_balance() -> None:
    adapter = SimulatedBinanceAdapter()
    adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    adapter.set_balance(customer_id="cust-1", currency="USDT", available=1000.0, reserved=0.0)
    balances = _run(adapter.get_balances(customer_id="cust-1"))
    assert len(balances) == 1
    assert balances[0].currency == "USDT"
    assert balances[0].available == 1000.0
    assert balances[0].total == 1000.0


def test_discover_instruments() -> None:
    adapter = SimulatedBinanceAdapter()
    instruments = _run(adapter.discover_instruments())
    symbols = {i.symbol for i in instruments}
    assert "BTC/USDT" in symbols
    assert "ETH/USDT" in symbols
    assert all(i.is_tradable for i in instruments)


def test_get_quote() -> None:
    adapter = SimulatedBinanceAdapter()
    quote = _run(adapter.get_quote(symbol="BTC/USDT"))
    assert quote.symbol == "BTC/USDT"
    assert quote.bid < quote.ask
    assert quote.last > 0


def test_place_simulated_order() -> None:
    adapter = SimulatedBinanceAdapter()
    adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    adapter.set_balance(customer_id="cust-1", currency="USDT", available=10000.0, reserved=0.0)

    result = _run(
        adapter.place_order(
            customer_id="cust-1",
            symbol="BTC/USDT",
            side="buy",
            quantity=0.001,
            price=None,
        )
    )
    assert result.status == "filled"
    assert result.filled_quantity == 0.001
    assert result.average_price is not None


def test_get_account_health() -> None:
    adapter = SimulatedBinanceAdapter()
    adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    health = _run(adapter.get_account_health(customer_id="cust-1"))
    assert health["status"] == "healthy"
    assert health["can_trade"] is True
    assert health["can_withdraw"] is False


def test_reconcile() -> None:
    adapter = SimulatedBinanceAdapter()
    adapter.register_connection(
        customer_id="cust-1",
        account_id="acc-1",
        key_id="key-1",
        key_permissions={
            "can_withdraw": False,
            "can_trade": True,
            "can_read": True,
        },
    )
    report = _run(adapter.reconcile(customer_id="cust-1"))
    assert report["reconciled"] is True
    assert report["provider"] == "binance"
    assert report["discrepancies"] == []
