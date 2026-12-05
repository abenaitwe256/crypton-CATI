"""Capital accounting module.

Requirement 13: accurate accounting across connected accounts.

Maintains separate balances for each currency:
- Available: funds ready for new orders
- Reserved: funds set aside (e.g. for profit reserve)
- Locked: funds locked by open orders
- Allocated: funds allocated to strategies but not yet deployed
- In-position: funds currently in open positions
- Pending settlement: funds awaiting settlement
- Withdrawable: funds eligible for withdrawal

Only funds explicitly authorized by the customer may be used.
Funds held by an exchange are NOT treated as funds held by CATI.
Capital is never double-allocated across concurrent strategies and orders.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class BalanceType(str, Enum):
    """Balance categories per currency."""

    AVAILABLE = "available"
    RESERVED = "reserved"
    LOCKED = "locked"
    ALLOCATED = "allocated"
    IN_POSITION = "in_position"
    PENDING_SETTLEMENT = "pending_settlement"
    WITHDRAWABLE = "withdrawable"


@dataclass(frozen=True)
class BalanceEntry:
    """A single balance entry for a currency and balance type."""

    currency: str
    balance_type: BalanceType
    amount_minor_units: int
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CapitalAccount:
    """A customer's capital account.

    Tracks balances across all balance types and currencies for a single
    customer. Isolated per customer — no cross-customer access.
    """

    customer_id: str
    balances: dict[tuple[str, str], BalanceEntry] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def get_balance(self, currency: str, balance_type: BalanceType) -> BalanceEntry | None:
        return self.balances.get((currency, balance_type.value))

    def get_available(self, currency: str) -> int:
        entry = self.get_balance(currency, BalanceType.AVAILABLE)
        return entry.amount_minor_units if entry else 0

    def get_withdrawable(self, currency: str) -> int:
        entry = self.get_balance(currency, BalanceType.WITHDRAWABLE)
        return entry.amount_minor_units if entry else 0

    def total_available_across_currencies(self) -> dict[str, int]:
        """Return available balance per currency."""
        result: dict[str, int] = {}
        for (currency, btype), entry in self.balances.items():
            if btype == BalanceType.AVAILABLE:
                result[currency] = entry.amount_minor_units
        return result

    def can_allocate(self, currency: str, amount_minor_units: int) -> bool:
        """Check if sufficient available capital exists for allocation."""
        return self.get_available(currency) >= amount_minor_units


class CapitalAccountingEngine:
    """Manages capital allocation and balance movements.

    All movements are recorded as ledger entries for auditability.
    Capital is never double-allocated.
    """

    def __init__(self) -> None:
        self._accounts: dict[str, CapitalAccount] = {}
        self._ledger: list[dict] = []

    def get_or_create_account(self, customer_id: str) -> CapitalAccount:
        if customer_id not in self._accounts:
            self._accounts[customer_id] = CapitalAccount(customer_id=customer_id)
        return self._accounts[customer_id]

    def get_account(self, customer_id: str) -> CapitalAccount | None:
        return self._accounts.get(customer_id)

    def set_balance(
        self,
        *,
        customer_id: str,
        currency: str,
        balance_type: BalanceType,
        amount_minor_units: int,
    ) -> None:
        """Set a balance entry (used for initialization/sync)."""
        account = self.get_or_create_account(customer_id)
        key = (currency, balance_type.value)
        entry = BalanceEntry(
            currency=currency,
            balance_type=balance_type,
            amount_minor_units=amount_minor_units,
        )
        account.balances[key] = entry
        account.updated_at = datetime.now(timezone.utc)
        self._ledger_append(
            customer_id=customer_id,
            action="balance_set",
            currency=currency,
            balance_type=balance_type.value,
            amount_minor_units=amount_minor_units,
        )

    def allocate_capital(
        self,
        *,
        customer_id: str,
        currency: str,
        amount_minor_units: int,
        purpose: str,
        reference_id: Optional[str] = None,
    ) -> bool:
        """Allocate available capital to a purpose (strategy, order, position).

        Fail-closed: rejects if insufficient available capital or if the
        allocation would double-allocate.
        """
        account = self.get_or_create_account(customer_id)
        available = account.get_available(currency)
        if available < amount_minor_units:
            self._ledger_append(
                customer_id=customer_id,
                action="allocation_rejected",
                currency=currency,
                balance_type=BalanceType.AVAILABLE.value,
                amount_minor_units=amount_minor_units,
                reason="insufficient_available_capital",
            )
            return False

        # Move from AVAILABLE to ALLOCATED.
        self._move_balance(
            customer_id=customer_id,
            currency=currency,
            from_type=BalanceType.AVAILABLE,
            to_type=BalanceType.ALLOCATED,
            amount_minor_units=amount_minor_units,
            action="capital_allocated",
            purpose=purpose,
            reference_id=reference_id,
        )
        return True

    def release_capital(
        self,
        *,
        customer_id: str,
        currency: str,
        amount_minor_units: int,
        purpose: str,
        reference_id: Optional[str] = None,
    ) -> bool:
        """Release allocated capital back to available."""
        account = self.get_or_create_account(customer_id)
        allocated = account.get_balance(currency, BalanceType.ALLOCATED)
        if allocated is None or allocated.amount_minor_units < amount_minor_units:
            return False
        self._move_balance(
            customer_id=customer_id,
            currency=currency,
            from_type=BalanceType.ALLOCATED,
            to_type=BalanceType.AVAILABLE,
            amount_minor_units=amount_minor_units,
            action="capital_released",
            purpose=purpose,
            reference_id=reference_id,
        )
        return True

    def lock_capital(
        self,
        *,
        customer_id: str,
        currency: str,
        amount_minor_units: int,
        purpose: str,
        reference_id: Optional[str] = None,
    ) -> bool:
        """Lock capital (e.g. for an open order)."""
        account = self.get_or_create_account(customer_id)
        available = account.get_available(currency)
        if available < amount_minor_units:
            return False
        self._move_balance(
            customer_id=customer_id,
            currency=currency,
            from_type=BalanceType.AVAILABLE,
            to_type=BalanceType.LOCKED,
            amount_minor_units=amount_minor_units,
            action="capital_locked",
            purpose=purpose,
            reference_id=reference_id,
        )
        return True

    def unlock_capital(
        self,
        *,
        customer_id: str,
        currency: str,
        amount_minor_units: int,
        purpose: str,
        reference_id: Optional[str] = None,
    ) -> bool:
        """Unlock capital back to available."""
        account = self.get_or_create_account(customer_id)
        locked = account.get_balance(currency, BalanceType.LOCKED)
        if locked is None or locked.amount_minor_units < amount_minor_units:
            return False
        self._move_balance(
            customer_id=customer_id,
            currency=currency,
            from_type=BalanceType.LOCKED,
            to_type=BalanceType.AVAILABLE,
            amount_minor_units=amount_minor_units,
            action="capital_unlocked",
            purpose=purpose,
            reference_id=reference_id,
        )
        return True

    def _move_balance(
        self,
        *,
        customer_id: str,
        currency: str,
        from_type: BalanceType,
        to_type: BalanceType,
        amount_minor_units: int,
        action: str,
        purpose: str,
        reference_id: Optional[str] = None,
    ) -> None:
        """Move amount from one balance type to another within a currency."""
        account = self.get_or_create_account(customer_id)
        from_key = (currency, from_type.value)
        to_key = (currency, to_type.value)

        from_entry = account.balances.get(from_key)
        if from_entry is None or from_entry.amount_minor_units < amount_minor_units:
            raise ValueError(f"insufficient {from_type.value} balance for {currency}")

        # Debit from source.
        account.balances[from_key] = BalanceEntry(
            currency=currency,
            balance_type=from_type,
            amount_minor_units=from_entry.amount_minor_units - amount_minor_units,
        )

        # Credit to destination.
        to_entry = account.balances.get(to_key)
        to_amount = (to_entry.amount_minor_units if to_entry else 0) + amount_minor_units
        account.balances[to_key] = BalanceEntry(
            currency=currency,
            balance_type=to_type,
            amount_minor_units=to_amount,
        )

        account.updated_at = datetime.now(timezone.utc)
        self._ledger_append(
            customer_id=customer_id,
            action=action,
            currency=currency,
            balance_type=to_type.value,
            amount_minor_units=amount_minor_units,
            purpose=purpose,
            reference_id=reference_id,
        )

    def _ledger_append(
        self,
        *,
        customer_id: str,
        action: str,
        currency: str,
        balance_type: str,
        amount_minor_units: int,
        reason: Optional[str] = None,
        purpose: Optional[str] = None,
        reference_id: Optional[str] = None,
    ) -> None:
        self._ledger.append(
            {
                "customer_id": customer_id,
                "action": action,
                "currency": currency,
                "balance_type": balance_type,
                "amount_minor_units": amount_minor_units,
                "reason": reason,
                "purpose": purpose,
                "reference_id": reference_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def get_ledger(self, customer_id: str, limit: int = 100) -> list[dict]:
        """Return ledger entries for a customer (most recent first)."""
        entries = [e for e in self._ledger if e["customer_id"] == customer_id]
        return entries[-limit:]

    def customer_isolation_check(self, customer_id_a: str, customer_id_b: str) -> bool:
        """Verify that two customers have no shared balance objects.

        Each customer has their own CapitalAccount with a separate balances
        dict. This confirms no cross-customer data sharing.
        """
        acct_a = self._accounts.get(customer_id_a)
        acct_b = self._accounts.get(customer_id_b)
        if acct_a is None or acct_b is None:
            return True
        # Different account objects with separate balance dicts = isolated.
        return acct_a is not acct_b and acct_a.balances is not acct_b.balances
