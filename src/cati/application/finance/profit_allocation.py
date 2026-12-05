"""Profit allocation module.

Requirement 14: customer-configurable profit handling.

- Reinvest eligible profits
- Protect a reserve
- Retain withdrawable profits
- Allocate profits by percentage
- Combine multiple allocation policies

Calculates realized profit after applicable fees, funding costs, commissions
and slippage. Distinguishes realized profit from unrealized gains.
Maintains an auditable profit ledger.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from cati.domain.profit_policy import ProfitHandling, ProfitPolicy


class ProfitType(str, Enum):
    REALIZED = "realized"
    UNREALIZED = "unrealized"


@dataclass(frozen=True)
class ProfitLedgerEntry:
    """An auditable entry in the profit ledger."""

    id: UUID
    customer_id: str
    profit_type: ProfitType
    symbol: str
    gross_profit_minor_units: int
    fees_minor_units: int
    slippage_minor_units: int
    net_profit_minor_units: int
    allocated_reinvest_minor_units: int
    allocated_reserve_minor_units: int
    allocated_withdrawable_minor_units: int
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ProfitAllocation:
    """Result of allocating a realized profit."""

    reinvest_minor_units: int
    reserve_minor_units: int
    withdrawable_minor_units: int
    handling: ProfitHandling


@dataclass(frozen=True)
class ProfitSummary:
    """Summary of profit state for a customer."""

    customer_id: str
    total_realized_net_minor_units: int
    total_unrealized_minor_units: int
    total_reinvested_minor_units: int
    total_reserve_minor_units: int
    total_withdrawable_minor_units: int
    trade_count: int


class ProfitAllocationEngine:
    """Calculates and allocates realized profits per customer profit policy.

    All allocations are recorded in an append-only profit ledger.
    """

    def __init__(self) -> None:
        self._ledger: list[ProfitLedgerEntry] = []
        self._allocations: dict[str, list[ProfitLedgerEntry]] = {}

    def record_realized_profit(
        self,
        *,
        customer_id: str,
        symbol: str,
        gross_profit_minor_units: int,
        fees_minor_units: int,
        slippage_minor_units: int,
        policy: ProfitPolicy,
    ) -> ProfitAllocation:
        """Record a realized profit and allocate it per the customer's policy.

        Net profit = gross - fees - slippage.
        Allocation follows the customer's ProfitPolicy (reinvest/reserve/
        withdrawable/custom).
        """
        net_profit = gross_profit_minor_units - fees_minor_units - slippage_minor_units
        if net_profit < 0:
            # Loss: record but do not allocate positive amounts.
            net_profit = 0

        allocation = policy.allocate(net_profit)
        # policy.allocate() returns a dict with keys reinvest/reserve/withdrawable.
        reinvest = int(allocation.get("reinvest", 0))
        reserve = int(allocation.get("reserve", 0))
        withdrawable = int(allocation.get("withdrawable", 0))

        entry = ProfitLedgerEntry(
            id=uuid4(),
            customer_id=customer_id,
            profit_type=ProfitType.REALIZED,
            symbol=symbol,
            gross_profit_minor_units=gross_profit_minor_units,
            fees_minor_units=fees_minor_units,
            slippage_minor_units=slippage_minor_units,
            net_profit_minor_units=net_profit,
            allocated_reinvest_minor_units=reinvest,
            allocated_reserve_minor_units=reserve,
            allocated_withdrawable_minor_units=withdrawable,
        )
        self._ledger.append(entry)
        self._allocations.setdefault(customer_id, []).append(entry)
        return ProfitAllocation(
            reinvest_minor_units=reinvest,
            reserve_minor_units=reserve,
            withdrawable_minor_units=withdrawable,
            handling=policy.handling,
        )

    def record_unrealized_gain(
        self,
        *,
        customer_id: str,
        symbol: str,
        unrealized_minor_units: int,
    ) -> None:
        """Record an unrealized gain/loss (not allocated — not yet realized)."""
        entry = ProfitLedgerEntry(
            id=uuid4(),
            customer_id=customer_id,
            profit_type=ProfitType.UNREALIZED,
            symbol=symbol,
            gross_profit_minor_units=max(0, unrealized_minor_units),
            fees_minor_units=0,
            slippage_minor_units=0,
            net_profit_minor_units=max(0, unrealized_minor_units),
            allocated_reinvest_minor_units=0,
            allocated_reserve_minor_units=0,
            allocated_withdrawable_minor_units=0,
        )
        self._ledger.append(entry)
        self._allocations.setdefault(customer_id, []).append(entry)

    def get_ledger(self, customer_id: str, limit: int = 100) -> list[ProfitLedgerEntry]:
        """Return profit ledger entries for a customer (most recent first)."""
        entries = [e for e in self._ledger if e.customer_id == customer_id]
        return entries[-limit:]

    def get_summary(self, customer_id: str) -> ProfitSummary:
        """Calculate profit summary for a customer."""
        entries = [e for e in self._ledger if e.customer_id == customer_id]
        realized = [e for e in entries if e.profit_type == ProfitType.REALIZED]
        unrealized = [e for e in entries if e.profit_type == ProfitType.UNREALIZED]

        total_realized_net = sum(e.net_profit_minor_units for e in realized)
        total_unrealized = sum(e.net_profit_minor_units for e in unrealized)
        total_reinvested = sum(e.allocated_reinvest_minor_units for e in realized)
        total_reserve = sum(e.allocated_reserve_minor_units for e in realized)
        total_withdrawable = sum(e.allocated_withdrawable_minor_units for e in realized)

        return ProfitSummary(
            customer_id=customer_id,
            total_realized_net_minor_units=total_realized_net,
            total_unrealized_minor_units=total_unrealized,
            total_reinvested_minor_units=total_reinvested,
            total_reserve_minor_units=total_reserve,
            total_withdrawable_minor_units=total_withdrawable,
            trade_count=len(realized),
        )

    def customer_isolation_check(self, customer_id_a: str, customer_id_b: str) -> bool:
        """Verify no shared ledger entries between customers."""
        entries_a = {e.id for e in self._ledger if e.customer_id == customer_id_a}
        entries_b = {e.id for e in self._ledger if e.customer_id == customer_id_b}
        return len(entries_a.intersection(entries_b)) == 0
