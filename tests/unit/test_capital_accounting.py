"""Tests for capital accounting (Stage 8, Requirement 13)."""

from cati.application.finance.capital_accounting import (
    BalanceType,
    CapitalAccountingEngine,
)


def test_available_balance_tracking() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,  # 1,000.00
    )
    account = engine.get_account("cust-1")
    assert account is not None
    assert account.get_available("USD") == 100000


def test_capital_allocation_moves_available_to_allocated() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    result = engine.allocate_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=30000,
        purpose="strategy_1",
    )
    assert result is True
    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 70000
    assert account.get_balance("USD", BalanceType.ALLOCATED).amount_minor_units == 30000


def test_allocation_rejects_insufficient_capital() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=10000,
    )
    result = engine.allocate_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=50000,
        purpose="strategy_1",
    )
    assert result is False
    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 10000


def test_capital_release_returns_to_available() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    engine.allocate_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=30000,
        purpose="strategy_1",
    )
    result = engine.release_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=30000,
        purpose="strategy_1",
    )
    assert result is True
    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 100000


def test_capital_lock_and_unlock() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    result = engine.lock_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=20000,
        purpose="order_1",
    )
    assert result is True
    account = engine.get_account("cust-1")
    assert account.get_available("USD") == 80000
    assert account.get_balance("USD", BalanceType.LOCKED).amount_minor_units == 20000

    result = engine.unlock_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=20000,
        purpose="order_1",
    )
    assert result is True
    assert account.get_available("USD") == 100000


def test_customer_isolation() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    engine.set_balance(
        customer_id="cust-2",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=50000,
    )
    assert engine.customer_isolation_check("cust-1", "cust-2") is True
    assert engine.get_account("cust-1").get_available("USD") == 100000
    assert engine.get_account("cust-2").get_available("USD") == 50000


def test_ledger_records_allocations() -> None:
    engine = CapitalAccountingEngine()
    engine.set_balance(
        customer_id="cust-1",
        currency="USD",
        balance_type=BalanceType.AVAILABLE,
        amount_minor_units=100000,
    )
    engine.allocate_capital(
        customer_id="cust-1",
        currency="USD",
        amount_minor_units=30000,
        purpose="strategy_1",
        reference_id="ref-1",
    )
    ledger = engine.get_ledger("cust-1")
    assert len(ledger) >= 2  # balance_set + capital_allocated
    alloc_entries = [e for e in ledger if e["action"] == "capital_allocated"]
    assert len(alloc_entries) == 1
    assert alloc_entries[0]["reference_id"] == "ref-1"
