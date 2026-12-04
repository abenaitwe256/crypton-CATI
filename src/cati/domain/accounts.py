"""Customer account domain model.

Pure domain logic: zero I/O, no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from .profit_policy import ProfitHandling, ProfitPolicy


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


@dataclass
class Balance:
    """A balance for a single currency within an account.

    Attributes:
        currency: ISO-4217 currency code.
        total: total minor units held.
        available: minor units available for new orders (not locked).
        locked: minor units locked by open orders.
    """

    currency: str
    total: int = 0
    available: int = 0
    locked: int = 0

    def __post_init__(self) -> None:
        self.currency = self.currency.strip().upper()
        if self.total < 0 or self.available < 0 or self.locked < 0:
            raise ValueError("balances cannot be negative")
        if self.available + self.locked != self.total:
            raise ValueError("available + locked must equal total")

    def is_sufficient(self, amount: int) -> bool:
        return self.available >= amount


@dataclass
class Account:
    """A customer account.

    Attributes:
        id: account UUID.
        customer_id: the customer who owns this account (isolation boundary).
        status: account lifecycle status.
        balances: map of currency code -> Balance.
        created_at: when the account was created.
        updated_at: when the account last changed.
    """

    customer_id: str
    id: UUID = field(default_factory=uuid4)
    status: AccountStatus = AccountStatus.ACTIVE
    autonomy_mode: str = "ai_market_observer"
    profit_policy: ProfitPolicy = field(
        default_factory=lambda: ProfitPolicy(handling=ProfitHandling.REINVEST)
    )
    balances: dict[str, Balance] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_active(self) -> bool:
        return self.status == AccountStatus.ACTIVE

    def get_balance(self, currency: str) -> Balance | None:
        return self.balances.get(currency.strip().upper())

    def can_spend(self, currency: str, amount: int) -> bool:
        if not self.is_active():
            return False
        balance = self.get_balance(currency)
        if balance is None:
            return False
        return balance.is_sufficient(amount)

    def __repr__(self) -> str:
        return f"Account(id={self.id}, customer_id={self.customer_id}, status={self.status.value})"
