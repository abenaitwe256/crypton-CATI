"""Simulated Binance exchange adapter.

Stage 7 — Provider integrations. This is a simulation/mock adapter that
follows the Binance API contract but does NOT make real API calls, does NOT
store real secrets, and does NOT place real orders. It is used for paper
trading, local development, and provider-contract testing.

Live exchange integrations are NOT claimed to exist — this is a simulated
provider that mirrors the Binance interface.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from cati.adapters.exchanges.provider import (
    ExchangeBalance,
    ExchangeInstrument,
    ExchangeKeyValidationResult,
    ExchangeKeyValidator,
    ExchangeOrderResult,
    ExchangeProvider,
    ExchangeProviderPort,
    ExchangeQuote,
    ProviderCapability,
)


class SimulatedBinanceAdapter(ExchangeProviderPort):
    """Simulated Binance provider adapter.

    All methods return simulated/deterministic results. No network calls are
    made. Used for paper trading and provider-contract verification.
    """

    provider = ExchangeProvider.BINANCE

    def __init__(self) -> None:
        self._validator = ExchangeKeyValidator()
        # Simulated stored connections keyed by customer_id.
        # In production, credentials would be encrypted and stored server-side.
        self._connections: dict[str, dict] = {}
        # Simulated balances per customer.
        self._balances: dict[str, list[ExchangeBalance]] = {}
        # Simulated orders per customer.
        self._orders: dict[str, dict[str, ExchangeOrderResult]] = {}

    async def authenticate(self, *, api_key_id: str) -> bool:
        """Simulate authentication. Never exposes or stores the secret."""
        return any(conn.get("key_id") == api_key_id for conn in self._connections.values())

    async def validate_key_permissions(self, *, api_key_id: str) -> ExchangeKeyValidationResult:
        """Validate key permissions. Rejects withdrawal-enabled keys."""
        for conn in self._connections.values():
            if conn.get("key_id") == api_key_id:
                permissions = conn.get("key_permissions", {})
                return self._validator.validate(
                    provider=ExchangeProvider.BINANCE,
                    key_permissions=permissions,
                )
        return ExchangeKeyValidationResult(
            valid=False,
            reason="unknown API key ID",
            has_withdrawal_permission=False,
            permitted_capabilities=frozenset(),
        )

    def register_connection(
        self,
        *,
        customer_id: str,
        account_id: str,
        key_id: str,
        key_permissions: dict,
    ) -> ExchangeKeyValidationResult:
        """Register a customer's exchange connection.

        Validates key permissions before accepting the connection.
        Withdrawal-enabled keys are rejected.
        """
        validation = self._validator.validate(
            provider=ExchangeProvider.BINANCE,
            key_permissions=key_permissions,
        )
        if not validation.valid:
            return validation

        self._connections[customer_id] = {
            "provider": ExchangeProvider.BINANCE,
            "account_id": account_id,
            "key_id": key_id,
            "capabilities": validation.permitted_capabilities,
            "is_active": True,
        }
        self._balances.setdefault(customer_id, [])
        self._orders.setdefault(customer_id, {})
        return validation

    async def get_balances(self, *, customer_id: str) -> list[ExchangeBalance]:
        """Retrieve simulated balances per currency."""
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            return []
        return list(self._balances.get(customer_id, []))

    def set_balance(
        self, *, customer_id: str, currency: str, available: float, reserved: float
    ) -> None:
        """Test helper: set a simulated balance for a customer."""
        self._balances.setdefault(customer_id, [])
        self._balances[customer_id] = [
            b for b in self._balances[customer_id] if b.currency != currency
        ]
        self._balances[customer_id].append(
            ExchangeBalance(
                currency=currency,
                available=available,
                reserved=reserved,
                total=available + reserved,
            )
        )

    async def discover_instruments(self) -> list[ExchangeInstrument]:
        """Return a simulated list of tradable instruments."""
        return [
            ExchangeInstrument(
                symbol="BTC/USDT",
                base_currency="BTC",
                quote_currency="USDT",
                is_tradable=True,
                min_order_size=0.0001,
                price_precision=2,
                quantity_precision=8,
            ),
            ExchangeInstrument(
                symbol="ETH/USDT",
                base_currency="ETH",
                quote_currency="USDT",
                is_tradable=True,
                min_order_size=0.001,
                price_precision=2,
                quantity_precision=8,
            ),
            ExchangeInstrument(
                symbol="SOL/USDT",
                base_currency="SOL",
                quote_currency="USDT",
                is_tradable=True,
                min_order_size=0.01,
                price_precision=3,
                quantity_precision=8,
            ),
        ]

    async def get_quote(self, *, symbol: str) -> ExchangeQuote:
        """Return a simulated quote for a symbol."""
        simulated_prices = {
            "BTC/USDT": Decimal("60000.00"),
            "ETH/USDT": Decimal("3000.00"),
            "SOL/USDT": Decimal("100.00"),
        }
        base = simulated_prices.get(symbol.upper(), Decimal("1.00"))
        spread = base * Decimal("0.0005")
        return ExchangeQuote(
            symbol=symbol.upper(),
            bid=float(base - spread / 2),
            ask=float(base + spread / 2),
            last=float(base),
            timestamp=datetime.now(timezone.utc),
        )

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
        """Place a simulated order on Binance.

        Only spot trading is permitted unless the customer has authorized
        margin/futures capabilities. Withdrawal is never permitted.
        """
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            raise ValueError("no active exchange connection for customer")

        if ProviderCapability.SPOT_TRADING not in conn["capabilities"]:
            raise ValueError("spot trading not authorized for this connection")

        quote = await self.get_quote(symbol=symbol)
        fill_price = quote.ask if side.lower() == "buy" else quote.bid
        if price is not None and side.lower() == "buy" and fill_price > price:
            status = "rejected"
            filled_qty = 0.0
        elif price is not None and side.lower() == "sell" and fill_price < price:
            status = "rejected"
            filled_qty = 0.0
        else:
            status = "filled"
            filled_qty = quantity

        order_id = str(uuid4())
        result = ExchangeOrderResult(
            order_id=order_id,
            client_order_id=client_order_id,
            symbol=symbol.upper(),
            status=status,
            filled_quantity=filled_qty,
            average_price=fill_price if status == "filled" else None,
            timestamp=datetime.now(timezone.utc),
        )
        self._orders.setdefault(customer_id, {})[order_id] = result
        return result

    async def cancel_order(self, *, customer_id: str, order_id: str) -> bool:
        """Cancel a simulated order."""
        orders = self._orders.get(customer_id, {})
        order = orders.get(order_id)
        if order is None:
            return False
        if order.status in ("filled", "cancelled", "rejected"):
            return False
        return False

    async def get_order(self, *, customer_id: str, order_id: str) -> ExchangeOrderResult:
        """Retrieve a simulated order."""
        orders = self._orders.get(customer_id, {})
        order = orders.get(order_id)
        if order is None:
            raise ValueError(f"order {order_id} not found")
        return order

    async def get_positions(self, *, customer_id: str) -> list[dict]:
        """Retrieve simulated positions (derived from filled orders)."""
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            return []
        positions = []
        for order in self._orders.get(customer_id, {}).values():
            if order.status == "filled":
                positions.append(
                    {
                        "symbol": order.symbol,
                        "side": "buy",
                        "quantity": order.filled_quantity,
                        "entry_price": order.average_price or 0.0,
                    }
                )
        return positions

    async def get_trade_history(self, *, customer_id: str, limit: int = 100) -> list[dict]:
        """Retrieve simulated trade history."""
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            return []
        trades = []
        for order in list(self._orders.get(customer_id, {}).values())[-limit:]:
            if order.status == "filled":
                trades.append(
                    {
                        "order_id": order.order_id,
                        "symbol": order.symbol,
                        "quantity": order.filled_quantity,
                        "price": order.average_price or 0.0,
                        "timestamp": order.timestamp.isoformat(),
                    }
                )
        return trades

    async def get_transaction_history(self, *, customer_id: str, limit: int = 100) -> list[dict]:
        """Retrieve simulated transaction history (empty — no withdrawals)."""
        return []

    async def get_execution_status(self, *, customer_id: str, order_id: str) -> str:
        """Retrieve the execution status of a simulated order."""
        order = await self.get_order(customer_id=customer_id, order_id=order_id)
        return order.status

    async def get_account_health(self, *, customer_id: str) -> dict:
        """Retrieve simulated account health."""
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            return {"status": "disconnected", "can_trade": False}
        return {
            "status": "healthy",
            "can_trade": True,
            "can_withdraw": False,
            "capabilities": [c.value for c in conn["capabilities"]],
        }

    async def reconcile(self, *, customer_id: str) -> dict:
        """Reconcile local state with the exchange (simulated)."""
        conn = self._connections.get(customer_id)
        if conn is None or not conn["is_active"]:
            return {
                "customer_id": customer_id,
                "provider": self.provider.value,
                "reconciled": False,
                "discrepancies": ["no active connection"],
            }
        return {
            "customer_id": customer_id,
            "provider": self.provider.value,
            "reconciled": True,
            "discrepancies": [],
            "orders_checked": len(self._orders.get(customer_id, {})),
        }
