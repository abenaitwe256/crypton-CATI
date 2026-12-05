"""Tests for withdrawal authorization (Stage 8, Requirement 15)."""

from cati.application.finance.withdrawal_authorization import (
    WithdrawalConfig,
    WithdrawalAuthorizationEngine,
)


def test_withdrawal_not_authorized_by_default() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(customer_id="cust-1")
    engine.set_config(config)
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert evaluation.allowed is False
    assert "not authorized" in evaluation.reason


def test_withdrawal_authorized_with_config() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(
        customer_id="cust-1",
        withdrawal_enabled=True,
        approved_destinations=frozenset({"0xdest"}),
        minimum_withdrawal_minor_units=100,
        maximum_per_transaction_minor_units=5000,
    )
    engine.set_config(config)
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert evaluation.allowed is True
    assert evaluation.amount_minor_units == 1000


def test_emergency_disable_blocks_withdrawals() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(
        customer_id="cust-1",
        withdrawal_enabled=True,
        approved_destinations=frozenset({"0xdest"}),
    )
    engine.set_config(config)
    engine.disable_emergency("cust-1")
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert evaluation.allowed is False
    assert "emergency" in evaluation.reason.lower()

    engine.enable_emergency("cust-1")
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert evaluation.allowed is True


def test_unapproved_destination_rejected() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(
        customer_id="cust-1",
        withdrawal_enabled=True,
        approved_destinations=frozenset({"0xapproved"}),
    )
    engine.set_config(config)
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xunapproved",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert evaluation.allowed is False
    assert "destination" in evaluation.reason.lower()


def test_daily_limit_enforced() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(
        customer_id="cust-1",
        withdrawal_enabled=True,
        approved_destinations=frozenset({"0xdest"}),
        daily_limit_minor_units=5000,
    )
    engine.set_config(config)

    # First withdrawal within limit.
    eval1 = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=3000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert eval1.allowed is True

    # Approve and track.
    request = engine.request_withdrawal(
        customer_id="cust-1", destination="0xdest", amount_minor_units=3000, currency="USD"
    )
    engine.approve_withdrawal(request_id=request.id, available_withdrawable_minor_units=10000)

    # Second withdrawal would exceed daily limit.
    eval2 = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=3000,
        currency="USD",
        available_withdrawable_minor_units=10000,
    )
    assert eval2.allowed is False
    assert "daily" in eval2.reason.lower()


def test_insufficient_withdrawable_funds_rejected() -> None:
    engine = WithdrawalAuthorizationEngine()
    config = WithdrawalConfig(
        customer_id="cust-1",
        withdrawal_enabled=True,
        approved_destinations=frozenset({"0xdest"}),
    )
    engine.set_config(config)
    evaluation = engine.evaluate_withdrawal(
        customer_id="cust-1",
        destination="0xdest",
        amount_minor_units=1000,
        currency="USD",
        available_withdrawable_minor_units=500,  # insufficient
    )
    assert evaluation.allowed is False
    assert "insufficient" in evaluation.reason.lower()
