"""Execution orchestrator.

Routes validated trade signals through:
1. Deterministic risk engine (final veto)
2. Trade quota checks (ceiling, not target)
3. Broker execution (paper or live adapter)
4. Idempotent order placement (duplicate prevention)
5. Audit logging

Live trading is disabled by default; orchestrator never places real orders
unless live_trading_enabled is explicitly set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from cati.application.analysis.signals import Signal, SignalDecision
from cati.application.analysis.validation import SignalValidator
from cati.application.ports import AuditRepository, BrokerPort, OrderRepository
from cati.application.supervision.types import TradeQuota
from cati.domain.instruments import Instrument
from cati.domain.orders import Order, OrderSide, OrderType
from cati.domain.risk import RiskEngine, RiskLimits, RiskVerdict


class ExecutionResult(str, Enum):
    ACCEPTED = "accepted"
    REJECTED_RISK = "rejected_risk"
    REJECTED_QUOTA = "rejected_quota"
    REJECTED_VALIDATION = "rejected_validation"
    DUPLICATE = "duplicate"
    EXECUTED = "executed"
    LIVE_TRADING_DISABLED = "live_trading_disabled"


@dataclass(frozen=True)
class OrderIntent:
    """A customer-authorized order intent ready for execution."""

    customer_id: str
    symbol: str
    side: str
    quantity: Decimal
    price: Optional[Decimal]
    order_type: str = "market"
    client_order_id: Optional[str] = None
    signal_id: Optional[UUID] = None


@dataclass(frozen=True)
class ExecutionOutcome:
    """Outcome of attempting to execute an order intent."""

    result: ExecutionResult
    order_id: Optional[UUID]
    client_order_id: Optional[str]
    reason: str
    details: dict
    executed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ExecutionConfig:
    live_trading_enabled: bool = False
    require_risk_approval: bool = True
    require_validation: bool = True


class ExecutionOrchestrator:
    """Orchestrates trade execution with safety gates."""

    def __init__(
        self,
        *,
        broker: BrokerPort,
        order_repo: OrderRepository,
        audit_repo: AuditRepository,
        risk_engine: RiskEngine,
        risk_limits: RiskLimits,
        validator: SignalValidator,
        quota: Optional[TradeQuota] = None,
        config: ExecutionConfig | None = None,
    ) -> None:
        self._broker = broker
        self._order_repo = order_repo
        self._audit_repo = audit_repo
        self._risk_engine = risk_engine
        self._risk_limits = risk_limits
        self._validator = validator
        self._quota = quota
        self._config = config or ExecutionConfig()

    def execute_signal(
        self,
        *,
        signal: Signal,
        customer_id: str,
        available_capital_minor: int = 0,
        current_open_positions: int = 0,
        trades_today: int = 0,
        trades_this_session: int = 0,
        trades_during_offline: int = 0,
    ) -> ExecutionOutcome:
        """Execute a validated signal end-to-end with all safety gates."""
        # --- 1. Live trading disabled (fail-closed by default) ---
        if not self._config.live_trading_enabled:
            self._audit(
                customer_id,
                "execution_blocked",
                {
                    "signal_id": str(signal.id),
                    "symbol": signal.symbol,
                    "reason": "live_trading_disabled",
                },
                "rejected",
            )
            return ExecutionOutcome(
                result=ExecutionResult.LIVE_TRADING_DISABLED,
                order_id=None,
                client_order_id=None,
                reason="live trading is disabled; paper trading only",
                details={"signal_id": str(signal.id)},
            )

        # --- 2. NO_TRADE / HOLD signals: nothing to execute ---
        if signal.decision not in (SignalDecision.BUY, SignalDecision.SELL):
            return ExecutionOutcome(
                result=ExecutionResult.ACCEPTED,
                order_id=None,
                client_order_id=None,
                reason=f"signal decision is {signal.decision.value}; no order",
                details={"signal_id": str(signal.id)},
            )

        # --- 3. Signal validation ---
        if self._config.require_validation:
            validation = self._validator.validate(
                signal=signal,
                available_capital_minor=available_capital_minor,
            )
            if not validation.valid:
                self._audit(
                    customer_id,
                    "execution_rejected_validation",
                    {
                        "signal_id": str(signal.id),
                        "symbol": signal.symbol,
                        "reasons": validation.rejected_reasons,
                    },
                    "rejected",
                )
                return ExecutionOutcome(
                    result=ExecutionResult.REJECTED_VALIDATION,
                    order_id=None,
                    client_order_id=None,
                    reason="; ".join(validation.rejected_reasons),
                    details={"signal_id": str(signal.id)},
                )

        # --- 4. Trade quota (ceiling, not target) ---
        if self._quota is not None:
            allowed, quota_reason = self._quota.check_quota_capacity(
                current_open_positions=current_open_positions,
                trades_today=trades_today,
                trades_this_session=trades_this_session,
                trades_during_offline=trades_during_offline,
            )
            if not allowed:
                self._audit(
                    customer_id,
                    "execution_rejected_quota",
                    {
                        "signal_id": str(signal.id),
                        "symbol": signal.symbol,
                        "reason": quota_reason,
                    },
                    "rejected",
                )
                return ExecutionOutcome(
                    result=ExecutionResult.REJECTED_QUOTA,
                    order_id=None,
                    client_order_id=None,
                    reason=quota_reason,
                    details={"signal_id": str(signal.id)},
                )

        # --- 5. Deterministic risk engine (final veto) ---
        risk_verdict = self._risk_engine.evaluate_order(
            order_quantity_minor_units=int(signal.position_size),
            order_value_minor_units=int(signal.capital_required),
            instrument_symbol=signal.symbol,
            position_quantity=int(signal.position_size),
            available_balance_minor_units=available_capital_minor,
            daily_exposure_so_far_minor_units=0,
            portfolio_equity_minor_units=available_capital_minor,
            market_data_fresh_seconds=signal.data_freshness_seconds,
            authorization_allowed=True,
        )
        if risk_verdict.overall == RiskVerdict.REJECTED:
            self._audit(
                customer_id,
                "execution_rejected_risk",
                {
                    "signal_id": str(signal.id),
                    "symbol": signal.symbol,
                    "reasons": risk_verdict.rejection_reasons,
                },
                "rejected",
            )
            return ExecutionOutcome(
                result=ExecutionResult.REJECTED_RISK,
                order_id=None,
                client_order_id=None,
                reason="; ".join(risk_verdict.rejection_reasons),
                details={"signal_id": str(signal.id)},
            )

        # --- 6. Build order intent with idempotency key ---
        client_order_id = f"cati-{signal.id}"
        _ = OrderIntent(
            customer_id=customer_id,
            symbol=signal.symbol,
            side=signal.decision.value,
            quantity=signal.position_size,
            price=signal.entry_price,
            order_type="market",
            client_order_id=client_order_id,
            signal_id=signal.id,
        )

        # --- 7. Idempotent placement: check for duplicate ---
        existing = self._find_existing_order(customer_id, client_order_id)
        if existing is not None:
            self._audit(
                customer_id,
                "execution_duplicate",
                {
                    "signal_id": str(signal.id),
                    "symbol": signal.symbol,
                    "client_order_id": client_order_id,
                    "existing_order_id": str(existing.id),
                },
                "duplicate",
            )
            return ExecutionOutcome(
                result=ExecutionResult.DUPLICATE,
                order_id=existing.id,
                client_order_id=client_order_id,
                reason="order already exists for this client_order_id",
                details={"signal_id": str(signal.id), "existing_order_id": str(existing.id)},
            )

        # --- 8. Execute via broker ---
        try:
            broker_result = self._broker.place_order(
                customer_id=customer_id,
                symbol=signal.symbol,
                side=signal.decision.value,
                quantity=signal.position_size,
                price=signal.entry_price,
            )
        except Exception as exc:  # broker failure -> fail-closed, no order
            self._audit(
                customer_id,
                "execution_broker_error",
                {
                    "signal_id": str(signal.id),
                    "symbol": signal.symbol,
                    "error": str(exc),
                },
                "failure",
            )
            return ExecutionOutcome(
                result=ExecutionResult.REJECTED_VALIDATION,
                order_id=None,
                client_order_id=None,
                reason=f"broker error: {exc}",
                details={"signal_id": str(signal.id)},
            )

        # --- 9. Persist order ---
        order = Order(
            customer_id=customer_id,
            instrument=Instrument.crypto_spot(signal.symbol, "BASE", "QUOTE"),
            side=OrderSide(signal.decision.value),
            order_type=OrderType.MARKET,
            quantity=int(signal.position_size),
            client_order_id=client_order_id,
        )
        order.mark_open()
        try:
            self._order_repo.add(order)
        except ValueError:
            # Race: another process inserted it first -> duplicate
            return ExecutionOutcome(
                result=ExecutionResult.DUPLICATE,
                order_id=order.id,
                client_order_id=client_order_id,
                reason="order already exists",
                details={"signal_id": str(signal.id)},
            )

        # --- 10. Audit success ---
        self._audit(
            customer_id,
            "order_executed",
            {
                "signal_id": str(signal.id),
                "order_id": str(order.id),
                "symbol": signal.symbol,
                "side": signal.decision.value,
                "quantity": str(signal.position_size),
                "price": str(signal.entry_price) if signal.entry_price else None,
            },
            "success",
        )

        return ExecutionOutcome(
            result=ExecutionResult.EXECUTED,
            order_id=order.id,
            client_order_id=client_order_id,
            reason="order executed (paper trading)",
            details={
                "signal_id": str(signal.id),
                "order_id": str(order.id),
                "broker_result": {
                    "status": broker_result.status,
                    "filled_quantity": str(broker_result.filled_quantity),
                    "average_price": str(broker_result.average_price)
                    if broker_result.average_price
                    else None,
                },
            },
        )

    def _find_existing_order(self, customer_id: str, client_order_id: str) -> Optional[object]:
        """Check for an existing order with this client_order_id."""
        orders = self._order_repo.list_by_customer(customer_id)
        for order in orders:
            if order.client_order_id == client_order_id:
                return order
        return None

    def _audit(
        self,
        customer_id: str,
        action: str,
        details: dict,
        outcome: str,
    ) -> None:
        if self._audit_repo is not None:
            self._audit_repo.append(
                customer_id=customer_id,
                action=action,
                details=details,
                outcome=outcome,
            )
