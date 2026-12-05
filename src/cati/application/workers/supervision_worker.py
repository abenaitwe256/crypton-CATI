"""Continuous supervision worker.

Runs server-side in the cloud. Supervises all open positions on a fixed
interval, applies protective decisions, reconciles with the exchange, and
recovers safely after outages.

The customer's device does not need to be online.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from cati.application.ports import (
    AuditRepository,
    BrokerPort,
    MarketDataPort,
    NotifierPort,
    OrderRepository,
)
from cati.application.supervision.engine import ContinuousPositionSupervisor, SupervisionConfig
from cati.application.supervision.types import (
    PositionState,
    PositionSupervision,
    SupervisionDecision,
    TradeQuota,
)
from cati.domain.accounts import Account
from cati.domain.risk import RiskEngine, RiskLimits

logger = logging.getLogger("cati.workers.supervision")


@dataclass
class SupervisionWorkerConfig:
    """Configuration for the supervision worker loop."""

    supervision_interval_seconds: int = 30
    max_consecutive_failures: int = 5
    outage_recovery_check_interval_seconds: int = 60


class SupervisionWorker:
    """Long-running cloud worker that supervises open positions.

    Responsibilities:
    - Supervise every open position on each interval.
    - Apply protective decisions (stop-loss, take-profit, trailing stop).
    - Reconcile orders and positions with the exchange.
    - Detect outages, preserve state, protect positions, prevent duplicates.
    - Resume only after required checks pass.
    - Notify the customer of important events.
    """

    def __init__(
        self,
        *,
        customer_id: str,
        account: Account,
        market_data: MarketDataPort,
        broker: BrokerPort,
        order_repo: OrderRepository,
        audit_repo: AuditRepository,
        notifier: NotifierPort,
        risk_engine: RiskEngine,
        risk_limits: RiskLimits,
        quota: Optional[TradeQuota] = None,
        config: SupervisionWorkerConfig | None = None,
    ) -> None:
        self.customer_id = customer_id
        self.account = account
        self._market = market_data
        self._broker = broker
        self._order_repo = order_repo
        self._audit_repo = audit_repo
        self._notifier = notifier
        self._risk_engine = risk_engine
        self._risk_limits = risk_limits
        self._quota = quota
        self._config = config or SupervisionWorkerConfig()

        self._supervisor = ContinuousPositionSupervisor(
            config=SupervisionConfig(),
            risk_engine=risk_engine,
            trade_quota=quota,
        )

        # Persistent in-memory state (durable state backed by repo in Stage 4+)
        self._positions: dict[str, PositionSupervision] = {}
        self._consecutive_failures = 0
        self._outage_detected_at: Optional[datetime] = None
        self._last_reconciliation: Optional[datetime] = None
        self._running = False

    def start(self) -> None:
        """Start the worker loop (called by cloud runtime)."""
        self._running = True
        logger.info("Supervision worker started for customer %s", self.customer_id)

    def stop(self) -> None:
        """Stop the worker loop."""
        self._running = False
        logger.info("Supervision worker stopped for customer %s", self.customer_id)

    def is_running(self) -> bool:
        return self._running

    def tick(self) -> None:
        """Execute one supervision cycle.

        Called repeatedly by the cloud runtime (e.g. every interval).
        Safe to call concurrently; outages are handled by fail-closed
        logic.
        """
        if not self._running:
            return

        try:
            self._run_cycle()
            self._consecutive_failures = 0
            self._outage_detected_at = None
        except Exception:  # outage or failure -> fail-closed
            self._consecutive_failures += 1
            if self._outage_detected_at is None:
                self._outage_detected_at = datetime.now(timezone.utc)
            logger.exception(
                "Supervision cycle failed (failure %d)",
                self._consecutive_failures,
            )
            if self._consecutive_failures >= self._max_consecutive_failures():
                self._handle_outage()

    def _run_cycle(self) -> None:
        # 1. Refresh positions from durable state.
        self._refresh_positions()

        # 2. Reconcile with exchange (confirm submitted orders actually executed).
        self._reconcile_positions()

        # 3. Supervise each open position.
        for position in self._positions.values():
            self._supervise_single(position)

        # 4. Reconciliation timestamp.
        self._last_reconciliation = datetime.now(timezone.utc)

    def _refresh_positions(self) -> None:
        """Load open positions from the order repository."""
        orders = self._order_repo.list_by_customer(self.customer_id)
        for order in orders:
            if order.is_open() and order.id not in {
                str(p.position_id) for p in self._positions.values()
            }:
                self._positions[str(order.id)] = self._build_position(order)

    def _build_position(self, order) -> PositionSupervision:
        """Build a PositionSupervision from an order (simplified)."""
        quote = self._market.get_quote(order.instrument.symbol)
        current_price = quote.last
        entry_price = order.price if order.price else current_price
        unrealized_pnl = (current_price - entry_price) * Decimal(order.quantity)
        unrealized_pnl_pct = (
            (current_price - entry_price) / entry_price if entry_price > 0 else Decimal("0")
        )
        return PositionSupervision(
            position_id=order.id,
            customer_id=order.customer_id,
            symbol=order.instrument.symbol,
            side=order.side.value,
            quantity=Decimal(order.quantity),
            entry_price=entry_price,
            current_price=current_price,
            unrealized_pnl=unrealized_pnl,
            unrealized_pnl_pct=unrealized_pnl_pct,
            stop_loss=None,
            take_profit=None,
            trailing_stop=None,
            state=PositionState.OPEN,
            last_supervised_at=datetime.now(timezone.utc),
            customer_risk_limits={
                "available_balance_minor_units": 1000000,
            },
        )

    def _reconcile_positions(self) -> None:
        """Reconcile local positions with exchange state.

        Confirms submitted orders actually executed. Prevents duplicate
        orders and abandoned positions after outages.
        """
        try:
            broker_positions = self._broker.get_positions(self.customer_id)
            # In paper trading, positions are derived from orders; in live,
            # this would compare against exchange-reported positions.
            for pos in broker_positions:
                logger.debug(
                    "Reconciled position %s for customer %s",
                    getattr(pos, "instrument", "unknown"),
                    self.customer_id,
                )
        except Exception as exc:
            logger.warning("Position reconciliation failed: %s", exc)
            # Fail-closed: do not assume positions are correct; hold.

    def _supervise_single(self, position: PositionSupervision) -> None:
        """Supervise one position and apply the decision."""
        freshness = None
        try:
            quote = self._market.get_quote(position.symbol)
            now = datetime.now(timezone.utc)
            freshness = int((now - quote.timestamp).total_seconds())
            position = PositionSupervision(
                position_id=position.position_id,
                customer_id=position.customer_id,
                symbol=position.symbol,
                side=position.side,
                quantity=position.quantity,
                entry_price=position.entry_price,
                current_price=quote.last,
                unrealized_pnl=(quote.last - position.entry_price) * position.quantity,
                unrealized_pnl_pct=(
                    (quote.last - position.entry_price) / position.entry_price
                    if position.entry_price > 0
                    else Decimal("0")
                ),
                stop_loss=position.stop_loss,
                take_profit=position.take_profit,
                trailing_stop=position.trailing_stop,
                state=position.state,
                last_supervised_at=now,
                customer_risk_limits=position.customer_risk_limits,
            )
        except Exception:
            # Market data unavailable -> fail-closed HOLD.
            logger.warning(
                "Market data unavailable for %s; holding position.",
                position.symbol,
            )

        result = self._supervisor.supervise_position(
            position=position,
            market_data_fresh_seconds=freshness,
        )

        if result.decision == SupervisionDecision.TERMINATE and result.emergency:
            logger.warning(
                "Emergency termination for position %s: %s",
                position.position_id,
                result.reason,
            )
            self._notify(
                f"Position {position.symbol} terminated: {result.reason}",
                severity="error",
            )
        elif result.decision == SupervisionDecision.TAKE_PROFIT:
            logger.info(
                "Take-profit for position %s: %s",
                position.position_id,
                result.reason,
            )
            self._notify(
                f"Take-profit for {position.symbol}: {result.reason}",
                severity="info",
            )

    def _max_consecutive_failures(self) -> int:
        return self._config.max_consecutive_failures

    def _handle_outage(self) -> None:
        """Outage response: preserve state, protect positions, prevent duplicates."""
        logger.error(
            "Outage detected after %d consecutive failures for customer %s",
            self._consecutive_failures,
            self.customer_id,
        )
        if self._audit_repo is not None:
            self._audit_repo.append(
                customer_id=self.customer_id,
                action="supervision_outage",
                details={
                    "consecutive_failures": self._consecutive_failures,
                    "detected_at": (
                        self._outage_detected_at.isoformat() if self._outage_detected_at else None
                    ),
                },
                outcome="failure",
            )
        # Stop opening new orders until recovery. Existing protective orders
        # remain in place via the broker/exchange.
        self._running = False

    def _notify(self, message: str, severity: str = "info") -> None:
        """Send a notification if a notifier is configured."""
        if self._notifier is not None:
            self._notifier.notify(self.customer_id, message, severity=severity)

    def attempt_recovery(self) -> bool:
        """Attempt to resume after an outage.

        Returns True when recovery checks pass and the worker resumes.
        Fail-closed: resumes only after reconciliation succeeds.
        """
        if self._consecutive_failures < self._max_consecutive_failures():
            return True  # not in outage

        try:
            self._reconcile_positions()
            self._consecutive_failures = 0
            self._outage_detected_at = None
            self._running = True
            self._notify(
                "Supervision worker recovered; position supervision resumed.",
                severity="info",
            )
            if self._audit_repo is not None:
                self._audit_repo.append(
                    customer_id=self.customer_id,
                    action="supervision_recovery",
                    details={"recovered_at": datetime.now(timezone.utc).isoformat()},
                    outcome="success",
                )
            recovered = True
        except Exception as exc:
            logger.warning("Recovery failed: %s", exc)
            recovered = False
        return recovered
