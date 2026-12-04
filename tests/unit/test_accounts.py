"""Unit tests for Account and Balance domain models."""

from cati.domain.accounts import Account, AccountStatus, Balance


def test_balance_available_plus_locked_equals_total() -> None:
    b = Balance(currency="USD", total=10000, available=7000, locked=3000)
    assert b.total == 10000
    assert b.available == 7000
    assert b.locked == 3000


def test_balance_mismatch_raises() -> None:
    try:
        Balance(currency="USD", total=10000, available=7000, locked=4000)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_can_spend_when_sufficient() -> None:
    account = Account(customer_id="cust-1")
    account.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    assert account.can_spend("USD", 5000)


def test_cannot_spend_when_insufficient() -> None:
    account = Account(customer_id="cust-1")
    account.balances["USD"] = Balance(currency="USD", total=1000, available=1000, locked=0)
    assert not account.can_spend("USD", 5000)


def test_cannot_spend_unknown_currency() -> None:
    account = Account(customer_id="cust-1")
    assert not account.can_spend("BTC", 1000)


def test_suspended_account_cannot_spend() -> None:
    account = Account(customer_id="cust-1", status=AccountStatus.SUSPENDED)
    account.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    assert not account.can_spend("USD", 1000)
