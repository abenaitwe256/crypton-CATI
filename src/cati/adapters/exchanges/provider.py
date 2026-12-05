"""Provider-neutral exchange integration contracts.

Stage 7 — Provider integrations. Defines the exchange provider contract that
all provider adapters (Binance, Coinbase, Kraken, OKX, Bybit, KuCoin) must
implement.

Security invariants (enforced by the base adapter and key validation):
- Only read/trade-only API keys are accepted.
- Keys with withdrawal permission are rejected.
- Margin, futures, and derivatives require separate customer authorization.
- No real orders are placed; live trading remains disabled by default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID


class ExchangeProvider(str, Enum):
    """Supported exchange providers in priority order."""

    BINANCE = "binance"
    COINBASE = "coinbase"
    KRAKEN = "kraken"
    OKX = "okx"
    BYBIT = "bybit"
    KUCOIN = "kucoin"


class ProviderCapability(str, Enum):
    """Provider capabilities that require separate customer authorization."""

    SPOT_TRADING = "spot_trading"
    MARGIN_TRADING = "margin_trading"
    FUTURES_TRADING = "futures_trading"
    DERIVATIVES_TRADING = "derivatives_trading"
    WITHDRAWAL = "withdrawal"  # never granted by CATI


@dataclass(frozen=True)
class ExchangeKeyValidationResult:
    """Result of validating an exchange API key's permissions.

    Attributes:
        valid: whether the key is acceptable for CATI use.
        reason: human-readable explanation.
        has_withdrawal_permission: whether the key can withdraw funds.
        permitted_capabilities: capabilities the key is authorized for.
    """

    valid: bool
    reason: str
    has_withdrawal_permission: bool = False
    permitted_capabilities: frozenset[ProviderCapability] = field(
        default_factory=lambda: frozenset({ProviderCapability.SPOT_TRADING})
    )


@dataclass(frozen=True)
class ExchangeConnection:
    """A customer's connected exchange account.

    Attributes:
        id: connection UUID.
        customer_id: the customer who owns this connection (isolation boundary).
        provider: the exchange provider.
        account_id: the customer's account identifier on the exchange.
        key_id: reference to the stored (encrypted) API key ID — never the secret.
        capabilities: capabilities the customer has authorized.
        is_active: whether the connection is currently active.
        created_at: when the connection was established.
        last_validated_at: when the key permissions were last validated.
    """

    id: UUID
    customer_id: str
    provider: ExchangeProvider
    account_id: str
    key_id: str
    capabilities: frozenset[ProviderCapability]
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now())
    last_validated_at: datetime = field(default_factory=lambda: datetime.now())


@dataclass(frozen=True)
class ExchangeBalance:
    """A balance on a connected exchange."""

    currency: str
    available: float  # available for trading
    reserved: float  # locked by open orders
    total: float  # available + reserved


@dataclass(frozen=True)
class ExchangeInstrument:
    """A tradable instrument on an exchange."""

    symbol: str
    base_currency: str
    quote_currency: str
    is_tradable: bool
    min_order_size: float
    price_precision: int
    quantity_precision: int


@dataclass(frozen=True)
class ExchangeQuote:
    """A market data quote from an exchange."""

    symbol: str
    bid: float
    ask: float
    last: float
    timestamp: datetime


@dataclass(frozen=True)
class ExchangeOrderResult:
    """Result of placing an order on an exchange."""

    order_id: str
    client_order_id: Optional[str]
    symbol: str
    status: str
    filled_quantity: float
    average_price: Optional[float]
    timestamp: datetime


class ExchangeKeyValidator:
    """Validates exchange API key permissions.

    Rejects keys with withdrawal permission. Only read/trade-only keys are
    accepted. Margin/futures/derivatives require separate authorization.
    """

    def validate(
        self,
        *,
        provider: ExchangeProvider,
        key_permissions: dict,
    ) -> ExchangeKeyValidationResult:
        """Validate key permissions for a provider.

        Args:
            provider: the exchange provider.
            key_permissions: dict describing the key's permissions, e.g.
                {"can_withdraw": True, "can_trade": True, "can_read": True,
                 "can_margin": False, "can_futures": False}

        Returns:
            ExchangeKeyValidationResult indicating whether the key is usable.
        """
        can_withdraw = bool(key_permissions.get("can_withdraw", False))
        can_trade = bool(key_permissions.get("can_trade", False))
        can_read = bool(key_permissions.get("can_read", False))
        can_margin = bool(key_permissions.get("can_margin", False))
        can_futures = bool(key_permissions.get("can_futures", False))

        # Withdrawal permission is never acceptable.
        if can_withdraw:
            return ExchangeKeyValidationResult(
                valid=False,
                reason="exchange API key has withdrawal permission; read/trade-only required",
                has_withdrawal_permission=True,
                permitted_capabilities=frozenset(),
            )

        # Must have at least read and trade permissions.
        if not (can_read and can_trade):
            return ExchangeKeyValidationResult(
                valid=False,
                reason="exchange API key must have read and trade permissions",
                has_withdrawal_permission=False,
                permitted_capabilities=frozenset(),
            )

        capabilities: set[ProviderCapability] = {
            ProviderCapability.SPOT_TRADING,
        }
        if can_margin:
            capabilities.add(ProviderCapability.MARGIN_TRADING)
        if can_futures:
            capabilities.add(ProviderCapability.FUTURES_TRADING)

        return ExchangeKeyValidationResult(
            valid=True,
            reason="key permissions acceptable (read/trade-only)",
            has_withdrawal_permission=False,
            permitted_capabilities=frozenset(capabilities),
        )


class ExchangeProviderPort:
    """Provider-neutral exchange integration contract.

    All provider adapters implement this interface. The application layer
    depends only on this port, never on a concrete provider.
    """

    provider: ExchangeProvider

    async def authenticate(self, *, api_key_id: str) -> bool:
        """Authenticate with the exchange using stored credentials.

        Returns True if authentication succeeds. Never exposes the secret.
        """
        raise NotImplementedError

    async def validate_key_permissions(self, *, api_key_id: str) -> ExchangeKeyValidationResult:
        """Validate the API key's permissions on the exchange."""
        raise NotImplementedError

    async def get_balances(self, *, customer_id: str) -> list[ExchangeBalance]:
        """Retrieve available and reserved balances per currency."""
        raise NotImplementedError

    async def discover_instruments(self) -> list[ExchangeInstrument]:
        """Discover tradable instruments on the exchange."""
        raise NotImplementedError

    async def get_quote(self, *, symbol: str) -> ExchangeQuote:
        """Retrieve a market data quote for a symbol."""
        raise NotImplementedError

    async def place_order(
        self,
        *,
        customer_id: str,
        symbol: str,
        side: str,
        quantity: float,
        price: Optional[float],
        client_order_id: Optional[str] = None,
    ) -> ExchangeOrderResult:
        """Place an order on the exchange.

        Only spot trading is supported unless the customer has separately
        authorized margin/futures capabilities.
        """
        raise NotImplementedError

    async def cancel_order(self, *, customer_id: str, order_id: str) -> bool:
        """Cancel an open order on the exchange."""
        raise NotImplementedError

    async def get_order(self, *, customer_id: str, order_id: str) -> ExchangeOrderResult:
        """Retrieve the status of an order."""
        raise NotImplementedError

    async def get_positions(self, *, customer_id: str) -> list[dict]:
        """Retrieve open positions for a customer."""
        raise NotImplementedError

    async def get_trade_history(self, *, customer_id: str, limit: int = 100) -> list[dict]:
        """Retrieve trade history for a customer."""
        raise NotImplementedError

    async def get_transaction_history(self, *, customer_id: str, limit: int = 100) -> list[dict]:
        """Retrieve transaction (deposit/withdrawal) history."""
        raise NotImplementedError

    async def get_execution_status(self, *, customer_id: str, order_id: str) -> str:
        """Retrieve the execution status of an order."""
        raise NotImplementedError

    async def get_account_health(self, *, customer_id: str) -> dict:
        """Retrieve account health information."""
        raise NotImplementedError

    async def reconcile(self, *, customer_id: str) -> dict:
        """Reconcile local state with the exchange.

        Returns a reconciliation report highlighting discrepancies.
        """
        raise NotImplementedError
