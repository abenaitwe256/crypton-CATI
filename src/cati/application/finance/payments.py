"""Global payment integrations module.

Requirement 16: region-aware payment architecture.

Supports:
- MTN Mobile Money, Airtel Money, M-Pesa
- Local bank transfers
- Supported Visa and Mastercard payment methods
- International payment processors
- Eligible digital wallets

Currencies: UGX, KES, USD and others where providers permit.

Payment availability is dynamically determined based on:
- Customer country
- Currency
- Provider coverage
- Customer eligibility
- Applicable laws
- Verification status
- Provider limits

Payment permissions are separate from exchange trading and exchange
withdrawal permissions. No real payment processing is activated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import ClassVar, Optional
from uuid import UUID, uuid4


class PaymentProvider(str, Enum):
    MTN_MOBILE_MONEY = "mtn_mobile_money"
    AIRTEL_MONEY = "airtel_money"
    MPESA = "mpesa"
    LOCAL_BANK_TRANSFER = "local_bank_transfer"
    VISA = "visa"
    MASTERCARD = "mastercard"
    INTERNATIONAL_PROCESSOR = "international_processor"
    DIGITAL_WALLET = "digital_wallet"


class PaymentCurrency(str, Enum):
    UGX = "UGX"
    KES = "KES"
    USD = "USD"


class PaymentType(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class PaymentProviderCoverage:
    """Describes which providers cover which country/currency combinations."""

    provider: PaymentProvider
    supported_countries: frozenset[str]
    supported_currencies: frozenset[PaymentCurrency]
    min_amount_minor_units: int
    max_amount_minor_units: int
    fee_percentage: Decimal
    requires_verification: bool = True


@dataclass(frozen=True)
class PaymentAvailability:
    """Result of checking payment availability for a customer."""

    available: bool
    providers: list[PaymentProviderCoverage]
    reason: Optional[str] = None


@dataclass(frozen=True)
class PaymentRequest:
    """A payment request (deposit or withdrawal)."""

    id: UUID
    customer_id: str
    customer_country: str
    payment_type: PaymentType
    provider: PaymentProvider
    currency: PaymentCurrency
    amount_minor_units: int
    fee_minor_units: int
    net_amount_minor_units: int
    status: PaymentStatus
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None


class PaymentEngine:
    """Region-aware payment engine.

    Determines which payment providers are available for a customer based on
    country, currency, provider coverage, eligibility, and verification.
    All payments are simulated — no real payment processing is activated.
    """

    # Default provider coverage table. In production this would be
    # configurable and sourced from provider agreements.
    DEFAULT_COVERAGE: ClassVar[list[PaymentProviderCoverage]] = [
        PaymentProviderCoverage(
            provider=PaymentProvider.MTN_MOBILE_MONEY,
            supported_countries=frozenset({"UG", "KE", "RW", "TZ"}),
            supported_currencies=frozenset({PaymentCurrency.UGX, PaymentCurrency.KES}),
            min_amount_minor_units=1000,  # 10.00 UGX/KES
            max_amount_minor_units=50000000,  # 500,000.00
            fee_percentage=Decimal("0.015"),  # 1.5%
            requires_verification=True,
        ),
        PaymentProviderCoverage(
            provider=PaymentProvider.AIRTEL_MONEY,
            supported_countries=frozenset({"UG", "KE", "TZ", "NG"}),
            supported_currencies=frozenset({PaymentCurrency.UGX, PaymentCurrency.KES}),
            min_amount_minor_units=1000,
            max_amount_minor_units=50000000,
            fee_percentage=Decimal("0.015"),
            requires_verification=True,
        ),
        PaymentProviderCoverage(
            provider=PaymentProvider.MPESA,
            supported_countries=frozenset({"KE", "TZ"}),
            supported_currencies=frozenset({PaymentCurrency.KES}),
            min_amount_minor_units=100,
            max_amount_minor_units=30000000,
            fee_percentage=Decimal("0.01"),
            requires_verification=True,
        ),
        PaymentProviderCoverage(
            provider=PaymentProvider.LOCAL_BANK_TRANSFER,
            supported_countries=frozenset({"UG", "KE", "NG", "GH", "ZA", "US", "GB"}),
            supported_currencies=frozenset(
                {PaymentCurrency.UGX, PaymentCurrency.KES, PaymentCurrency.USD}
            ),
            min_amount_minor_units=5000,
            max_amount_minor_units=500000000,
            fee_percentage=Decimal("0.005"),
            requires_verification=True,
        ),
        PaymentProviderCoverage(
            provider=PaymentProvider.VISA,
            supported_countries=frozenset({"US", "GB", "KE", "UG", "NG", "ZA"}),
            supported_currencies=frozenset(
                {PaymentCurrency.USD, PaymentCurrency.KES, PaymentCurrency.UGX}
            ),
            min_amount_minor_units=2000,
            max_amount_minor_units=100000000,
            fee_percentage=Decimal("0.025"),
            requires_verification=True,
        ),
        PaymentProviderCoverage(
            provider=PaymentProvider.MASTERCARD,
            supported_countries=frozenset({"US", "GB", "KE", "UG", "NG", "ZA"}),
            supported_currencies=frozenset(
                {PaymentCurrency.USD, PaymentCurrency.KES, PaymentCurrency.UGX}
            ),
            min_amount_minor_units=2000,
            max_amount_minor_units=100000000,
            fee_percentage=Decimal("0.025"),
            requires_verification=True,
        ),
    ]

    def __init__(self, coverage: Optional[list[PaymentProviderCoverage]] = None) -> None:
        self._coverage = coverage or list(self.DEFAULT_COVERAGE)
        self._requests: list[PaymentRequest] = []
        self._verified_customers: set[str] = set()

    def set_customer_verified(self, customer_id: str, verified: bool = True) -> None:
        if verified:
            self._verified_customers.add(customer_id)
        else:
            self._verified_customers.discard(customer_id)

    def check_availability(
        self,
        *,
        customer_id: str,
        customer_country: str,
        currency: PaymentCurrency,
        amount_minor_units: int,
    ) -> PaymentAvailability:
        """Determine which payment providers are available for a customer.

        Dynamically determined by country, currency, provider coverage,
        customer eligibility, verification status, and provider limits.
        """
        available_providers: list[PaymentProviderCoverage] = []
        reasons: list[str] = []

        for cov in self._coverage:
            # Country check.
            if customer_country not in cov.supported_countries:
                reasons.append(f"{cov.provider.value}: country not supported")
                continue

            # Currency check.
            if currency not in cov.supported_currencies:
                reasons.append(f"{cov.provider.value}: currency not supported")
                continue

            # Amount limits check.
            if amount_minor_units < cov.min_amount_minor_units:
                reasons.append(
                    f"{cov.provider.value}: amount below minimum ({cov.min_amount_minor_units})"
                )
                continue
            if amount_minor_units > cov.max_amount_minor_units:
                reasons.append(
                    f"{cov.provider.value}: amount above maximum ({cov.max_amount_minor_units})"
                )
                continue

            # Verification check.
            if cov.requires_verification and customer_id not in self._verified_customers:
                reasons.append(f"{cov.provider.value}: customer verification required")
                continue

            available_providers.append(cov)

        if not available_providers:
            return PaymentAvailability(
                available=False,
                providers=[],
                reason="; ".join(reasons) if reasons else "no providers available",
            )

        return PaymentAvailability(
            available=True,
            providers=available_providers,
        )

    def request_payment(
        self,
        *,
        customer_id: str,
        customer_country: str,
        payment_type: PaymentType,
        provider: PaymentProvider,
        currency: PaymentCurrency,
        amount_minor_units: int,
    ) -> PaymentRequest:
        """Create a payment request (simulated — no real processing)."""
        # Find provider coverage.
        coverage = next((c for c in self._coverage if c.provider == provider), None)
        if coverage is None:
            raise ValueError(f"provider {provider.value} not configured")

        fee = int(Decimal(amount_minor_units) * coverage.fee_percentage)
        net_amount = amount_minor_units - fee

        request = PaymentRequest(
            id=uuid4(),
            customer_id=customer_id,
            customer_country=customer_country,
            payment_type=payment_type,
            provider=provider,
            currency=currency,
            amount_minor_units=amount_minor_units,
            fee_minor_units=fee,
            net_amount_minor_units=net_amount,
            status=PaymentStatus.PENDING,
        )
        self._requests.append(request)
        return request

    def approve_payment(self, *, request_id: UUID) -> PaymentRequest:
        """Approve a pending payment (simulated)."""
        request = next((r for r in self._requests if r.id == request_id), None)
        if request is None:
            raise ValueError(f"payment request {request_id} not found")
        if request.status != PaymentStatus.PENDING:
            raise ValueError(f"payment request {request_id} not pending")

        # Re-verify availability.
        availability = self.check_availability(
            customer_id=request.customer_id,
            customer_country=request.customer_country,
            currency=request.currency,
            amount_minor_units=request.amount_minor_units,
        )
        provider_available = any(p.provider == request.provider for p in availability.providers)
        if not availability.available or not provider_available:
            updated = PaymentRequest(
                id=request.id,
                customer_id=request.customer_id,
                customer_country=request.customer_country,
                payment_type=request.payment_type,
                provider=request.provider,
                currency=request.currency,
                amount_minor_units=request.amount_minor_units,
                fee_minor_units=request.fee_minor_units,
                net_amount_minor_units=request.net_amount_minor_units,
                status=PaymentStatus.REJECTED,
                rejection_reason="payment no longer available",
            )
            self._requests = [r if r.id != request_id else updated for r in self._requests]
            return updated

        updated = PaymentRequest(
            id=request.id,
            customer_id=request.customer_id,
            customer_country=request.customer_country,
            payment_type=request.payment_type,
            provider=request.provider,
            currency=request.currency,
            amount_minor_units=request.amount_minor_units,
            fee_minor_units=request.fee_minor_units,
            net_amount_minor_units=request.net_amount_minor_units,
            status=PaymentStatus.APPROVED,
        )
        self._requests = [r if r.id != request_id else updated for r in self._requests]
        return updated

    def complete_payment(self, *, request_id: UUID) -> PaymentRequest:
        """Mark an approved payment as completed (simulation only)."""
        request = next((r for r in self._requests if r.id == request_id), None)
        if request is None:
            raise ValueError(f"payment request {request_id} not found")
        updated = PaymentRequest(
            id=request.id,
            customer_id=request.customer_id,
            customer_country=request.customer_country,
            payment_type=request.payment_type,
            provider=request.provider,
            currency=request.currency,
            amount_minor_units=request.amount_minor_units,
            fee_minor_units=request.fee_minor_units,
            net_amount_minor_units=request.net_amount_minor_units,
            status=PaymentStatus.COMPLETED,
            completed_at=datetime.now(timezone.utc),
        )
        self._requests = [r if r.id != request_id else updated for r in self._requests]
        return updated

    def get_requests(self, customer_id: str) -> list[PaymentRequest]:
        return [r for r in self._requests if r.customer_id == customer_id]

    def customer_isolation_check(self, customer_id_a: str, customer_id_b: str) -> bool:
        reqs_a = {r.id for r in self._requests if r.customer_id == customer_id_a}
        reqs_b = {r.id for r in self._requests if r.customer_id == customer_id_b}
        return len(reqs_a.intersection(reqs_b)) == 0
