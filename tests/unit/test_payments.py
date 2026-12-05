"""Tests for global payment integrations (Stage 8, Requirement 16)."""

from cati.application.finance.payments import (
    PaymentCurrency,
    PaymentEngine,
    PaymentProvider,
    PaymentStatus,
    PaymentType,
)


def test_mtn_mobile_money_available_for_uganda_ugx() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="UG",
        currency=PaymentCurrency.UGX,
        amount_minor_units=50000,
    )
    assert availability.available is True
    assert any(p.provider == PaymentProvider.MTN_MOBILE_MONEY for p in availability.providers)


def test_mpesa_available_for_kenya_kes() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="KE",
        currency=PaymentCurrency.KES,
        amount_minor_units=50000,
    )
    assert availability.available is True
    assert any(p.provider == PaymentProvider.MPESA for p in availability.providers)


def test_unavailable_country_returns_false() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="XX",  # unsupported country
        currency=PaymentCurrency.USD,
        amount_minor_units=10000,
    )
    assert availability.available is False


def test_unverified_customer_blocked() -> None:
    engine = PaymentEngine()
    # Customer not verified.
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="UG",
        currency=PaymentCurrency.UGX,
        amount_minor_units=50000,
    )
    assert availability.available is False


def test_amount_below_minimum_rejected() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="UG",
        currency=PaymentCurrency.UGX,
        amount_minor_units=100,  # below 1000 minimum
    )
    assert availability.available is False


def test_deposit_flow() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    availability = engine.check_availability(
        customer_id="cust-1",
        customer_country="UG",
        currency=PaymentCurrency.UGX,
        amount_minor_units=100000,
    )
    assert availability.available is True

    request = engine.request_payment(
        customer_id="cust-1",
        customer_country="UG",
        payment_type=PaymentType.DEPOSIT,
        provider=PaymentProvider.MTN_MOBILE_MONEY,
        currency=PaymentCurrency.UGX,
        amount_minor_units=100000,
    )
    assert request.status == PaymentStatus.PENDING
    assert request.fee_minor_units > 0
    assert request.net_amount_minor_units == 100000 - request.fee_minor_units

    approved = engine.approve_payment(request_id=request.id)
    assert approved.status == PaymentStatus.APPROVED

    completed = engine.complete_payment(request_id=request.id)
    assert completed.status == PaymentStatus.COMPLETED


def test_customer_isolation() -> None:
    engine = PaymentEngine()
    engine.set_customer_verified("cust-1", verified=True)
    engine.set_customer_verified("cust-2", verified=True)
    engine.check_availability(
        customer_id="cust-1",
        customer_country="UG",
        currency=PaymentCurrency.UGX,
        amount_minor_units=50000,
    )
    engine.check_availability(
        customer_id="cust-2",
        customer_country="KE",
        currency=PaymentCurrency.KES,
        amount_minor_units=50000,
    )
    assert engine.customer_isolation_check("cust-1", "cust-2") is True
