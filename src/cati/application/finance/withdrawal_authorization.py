"""Withdrawal authorization module.

Requirement 15: automatic withdrawals as a separately authorized capability.

Trading authorization must never grant withdrawal authorization.
Withdrawals use a separate secure authorization and provider flow.
Never require ordinary trading API keys to have withdrawal permissions.

- Withdrawal percentage
- Minimum withdrawal threshold
- Maximum amount per transaction
- Daily, weekly or monthly limits
- Approved destinations
- Withdrawal schedules
- Emergency disable controls

Only settled and eligible funds may be withdrawn. Never withdraw reserved,
locked, unsettled, or position-allocated funds.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4


class WithdrawalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WithdrawalFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


@dataclass(frozen=True)
class WithdrawalConfig:
    """Customer's withdrawal configuration. Separately authorized from trading."""

    customer_id: str
    withdrawal_enabled: bool = False  # separately authorized, defaults off
    withdrawal_percentage: int = 0  # % of withdrawable profits to auto-withdraw
    minimum_withdrawal_minor_units: int = 0
    maximum_per_transaction_minor_units: int = 0
    daily_limit_minor_units: int = 0
    weekly_limit_minor_units: int = 0
    monthly_limit_minor_units: int = 0
    approved_destinations: frozenset[str] = field(default_factory=frozenset)
    frequency: WithdrawalFrequency = WithdrawalFrequency.MONTHLY
    emergency_disable: bool = False  # emergency kill-switch for withdrawals
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_authorized(self) -> bool:
        return self.withdrawal_enabled and not self.emergency_disable


@dataclass(frozen=True)
class WithdrawalRequest:
    """A withdrawal request."""

    id: UUID
    customer_id: str
    destination: str
    amount_minor_units: int
    currency: str
    status: WithdrawalStatus
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    approved_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None


@dataclass(frozen=True)
class WithdrawalEvaluation:
    """Result of evaluating a withdrawal request against config and limits."""

    allowed: bool
    amount_minor_units: int
    reason: str
    remaining_daily_limit_minor_units: int = 0
    remaining_weekly_limit_minor_units: int = 0
    remaining_monthly_limit_minor_units: int = 0


class WithdrawalAuthorizationEngine:
    """Authorizes and tracks customer withdrawals.

    Separate from trading authorization. Enforces limits, destinations,
    and emergency disable.
    """

    def __init__(self) -> None:
        self._configs: dict[str, WithdrawalConfig] = {}
        self._requests: list[WithdrawalRequest] = []
        self._processed_today: dict[str, int] = {}  # customer_id -> amount
        self._processed_week: dict[str, int] = {}
        self._processed_month: dict[str, int] = {}

    def set_config(self, config: WithdrawalConfig) -> None:
        self._configs[config.customer_id] = config

    def get_config(self, customer_id: str) -> WithdrawalConfig | None:
        return self._configs.get(customer_id)

    def disable_emergency(self, customer_id: str) -> None:
        """Emergency disable — immediately blocks all withdrawals for a customer."""
        config = self._configs.get(customer_id)
        if config is None:
            config = WithdrawalConfig(customer_id=customer_id)
        # Replace with emergency-disabled version
        new_config = WithdrawalConfig(
            customer_id=customer_id,
            withdrawal_enabled=config.withdrawal_enabled,
            withdrawal_percentage=config.withdrawal_percentage,
            minimum_withdrawal_minor_units=config.minimum_withdrawal_minor_units,
            maximum_per_transaction_minor_units=config.maximum_per_transaction_minor_units,
            daily_limit_minor_units=config.daily_limit_minor_units,
            weekly_limit_minor_units=config.weekly_limit_minor_units,
            monthly_limit_minor_units=config.monthly_limit_minor_units,
            approved_destinations=config.approved_destinations,
            frequency=config.frequency,
            emergency_disable=True,
            created_at=config.created_at,
            updated_at=datetime.now(timezone.utc),
        )
        self._configs[customer_id] = new_config

    def enable_emergency(self, customer_id: str) -> None:
        """Re-enable withdrawals (removes emergency disable)."""
        config = self._configs.get(customer_id)
        if config is None:
            return
        new_config = WithdrawalConfig(
            customer_id=customer_id,
            withdrawal_enabled=config.withdrawal_enabled,
            withdrawal_percentage=config.withdrawal_percentage,
            minimum_withdrawal_minor_units=config.minimum_withdrawal_minor_units,
            maximum_per_transaction_minor_units=config.maximum_per_transaction_minor_units,
            daily_limit_minor_units=config.daily_limit_minor_units,
            weekly_limit_minor_units=config.weekly_limit_minor_units,
            monthly_limit_minor_units=config.monthly_limit_minor_units,
            approved_destinations=config.approved_destinations,
            frequency=config.frequency,
            emergency_disable=False,
            created_at=config.created_at,
            updated_at=datetime.now(timezone.utc),
        )
        self._configs[customer_id] = new_config

    def evaluate_withdrawal(
        self,
        *,
        customer_id: str,
        destination: str,
        amount_minor_units: int,
        currency: str,
        available_withdrawable_minor_units: int,
    ) -> WithdrawalEvaluation:
        """Evaluate whether a withdrawal is allowed under current config and limits.

        Fail-closed: any uncertainty denies the withdrawal.
        """
        config = self._configs.get(customer_id)
        if config is None:
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="no withdrawal configuration found",
            )

        # Emergency disable takes precedence.
        if config.emergency_disable:
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="withdrawals emergency-disabled",
            )

        # Withdrawal must be explicitly authorized.
        if not config.withdrawal_enabled:
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="withdrawal not authorized for this customer",
            )

        # Destination must be approved.
        if destination not in config.approved_destinations:
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="destination not in approved destinations",
            )

        # Minimum threshold.
        if (
            config.minimum_withdrawal_minor_units > 0
            and amount_minor_units < config.minimum_withdrawal_minor_units
        ):
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason=f"amount below minimum withdrawal threshold "
                f"({config.minimum_withdrawal_minor_units})",
            )

        # Maximum per transaction.
        if (
            config.maximum_per_transaction_minor_units > 0
            and amount_minor_units > config.maximum_per_transaction_minor_units
        ):
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason=f"amount exceeds maximum per transaction "
                f"({config.maximum_per_transaction_minor_units})",
            )

        # Sufficient withdrawable funds.
        if available_withdrawable_minor_units < amount_minor_units:
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="insufficient withdrawable funds",
            )

        # Daily limit.
        daily_used = self._processed_today.get(customer_id, 0)
        daily_remaining = max(0, config.daily_limit_minor_units - daily_used)
        if (
            config.daily_limit_minor_units > 0
            and daily_used + amount_minor_units > config.daily_limit_minor_units
        ):
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="would exceed daily withdrawal limit",
                remaining_daily_limit_minor_units=daily_remaining,
            )

        # Weekly limit.
        weekly_used = self._processed_week.get(customer_id, 0)
        weekly_remaining = max(0, config.weekly_limit_minor_units - weekly_used)
        if (
            config.weekly_limit_minor_units > 0
            and weekly_used + amount_minor_units > config.weekly_limit_minor_units
        ):
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="would exceed weekly withdrawal limit",
                remaining_weekly_limit_minor_units=weekly_remaining,
            )

        # Monthly limit.
        monthly_used = self._processed_month.get(customer_id, 0)
        monthly_remaining = max(0, config.monthly_limit_minor_units - monthly_used)
        if (
            config.monthly_limit_minor_units > 0
            and monthly_used + amount_minor_units > config.monthly_limit_minor_units
        ):
            return WithdrawalEvaluation(
                allowed=False,
                amount_minor_units=0,
                reason="would exceed monthly withdrawal limit",
                remaining_monthly_limit_minor_units=monthly_remaining,
            )

        return WithdrawalEvaluation(
            allowed=True,
            amount_minor_units=amount_minor_units,
            reason="withdrawal authorized",
            remaining_daily_limit_minor_units=daily_remaining,
            remaining_weekly_limit_minor_units=weekly_remaining,
            remaining_monthly_limit_minor_units=monthly_remaining,
        )

    def request_withdrawal(
        self,
        *,
        customer_id: str,
        destination: str,
        amount_minor_units: int,
        currency: str,
    ) -> WithdrawalRequest:
        """Create a withdrawal request (pending approval)."""
        request = WithdrawalRequest(
            id=uuid4(),
            customer_id=customer_id,
            destination=destination,
            amount_minor_units=amount_minor_units,
            currency=currency,
            status=WithdrawalStatus.PENDING,
        )
        self._requests.append(request)
        return request

    def approve_withdrawal(
        self,
        *,
        request_id: UUID,
        available_withdrawable_minor_units: int,
    ) -> WithdrawalRequest:
        """Approve a pending withdrawal. Re-evaluates against current limits."""
        request = next((r for r in self._requests if r.id == request_id), None)
        if request is None:
            raise ValueError(f"withdrawal request {request_id} not found")
        if request.status != WithdrawalStatus.PENDING:
            raise ValueError(f"withdrawal request {request_id} not pending")

        evaluation = self.evaluate_withdrawal(
            customer_id=request.customer_id,
            destination=request.destination,
            amount_minor_units=request.amount_minor_units,
            currency=request.currency,
            available_withdrawable_minor_units=available_withdrawable_minor_units,
        )
        if not evaluation.allowed:
            updated = WithdrawalRequest(
                id=request.id,
                customer_id=request.customer_id,
                destination=request.destination,
                amount_minor_units=request.amount_minor_units,
                currency=request.currency,
                status=WithdrawalStatus.REJECTED,
                rejection_reason=evaluation.reason,
            )
            self._requests = [r if r.id != request_id else updated for r in self._requests]
            return updated

        # Track against limits.
        self._processed_today[request.customer_id] = (
            self._processed_today.get(request.customer_id, 0) + request.amount_minor_units
        )
        self._processed_week[request.customer_id] = (
            self._processed_week.get(request.customer_id, 0) + request.amount_minor_units
        )
        self._processed_month[request.customer_id] = (
            self._processed_month.get(request.customer_id, 0) + request.amount_minor_units
        )

        updated = WithdrawalRequest(
            id=request.id,
            customer_id=request.customer_id,
            destination=request.destination,
            amount_minor_units=request.amount_minor_units,
            currency=request.currency,
            status=WithdrawalStatus.APPROVED,
            approved_at=datetime.now(timezone.utc),
        )
        self._requests = [r if r.id != request_id else updated for r in self._requests]
        return updated

    def complete_withdrawal(self, *, request_id: UUID) -> WithdrawalRequest:
        """Mark an approved withdrawal as completed (simulation only)."""
        request = next((r for r in self._requests if r.id == request_id), None)
        if request is None:
            raise ValueError(f"withdrawal request {request_id} not found")
        updated = WithdrawalRequest(
            id=request.id,
            customer_id=request.customer_id,
            destination=request.destination,
            amount_minor_units=request.amount_minor_units,
            currency=request.currency,
            status=WithdrawalStatus.COMPLETED,
            approved_at=request.approved_at,
            completed_at=datetime.now(timezone.utc),
        )
        self._requests = [r if r.id != request_id else updated for r in self._requests]
        return updated

    def get_requests(self, customer_id: str) -> list[WithdrawalRequest]:
        return [r for r in self._requests if r.customer_id == customer_id]

    def customer_isolation_check(self, customer_id_a: str, customer_id_b: str) -> bool:
        reqs_a = {r.id for r in self._requests if r.customer_id == customer_id_a}
        reqs_b = {r.id for r in self._requests if r.customer_id == customer_id_b}
        return len(reqs_a.intersection(reqs_b)) == 0
