"""Notification service.

Manages customer notifications for trade events, risk events, outages,
and system alerts. All notifications are stored server-side and delivered
through configured channels (log, email, push, SMS).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4


class NotificationSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class NotificationType(str, Enum):
    TRADE_EXECUTED = "trade_executed"
    TRADE_REJECTED = "trade_rejected"
    POSITION_TERMINATED = "position_terminated"
    TAKE_PROFIT = "take_profit"
    STOP_LOSS = "stop_loss"
    SUPERVISION_OUTAGE = "supervision_outage"
    SUPERVISION_RECOVERY = "supervision_recovery"
    AUTONOMY_MODE_CHANGED = "autonomy_mode_changed"
    PROFIT_POLICY_CHANGED = "profit_policy_changed"
    WITHDRAWAL_COMPLETED = "withdrawal_completed"
    WITHDRAWAL_REJECTED = "withdrawal_rejected"
    PAYMENT_COMPLETED = "payment_completed"
    SECURITY_ALERT = "security_alert"


@dataclass(frozen=True)
class Notification:
    """A customer notification."""

    id: UUID
    customer_id: str
    type: NotificationType
    severity: NotificationSeverity
    title: str
    message: str
    read: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    read_at: Optional[datetime] = None


class NotificationService:
    """Server-side notification service.

    Stores notifications and delivers them through a notifier port.
    """

    def __init__(self, notifier, audit_repo=None) -> None:
        self._notifier = notifier
        self._audit_repo = audit_repo
        self._notifications: dict[str, list[Notification]] = {}

    def create(
        self,
        *,
        customer_id: str,
        type: NotificationType,
        severity: NotificationSeverity,
        title: str,
        message: str,
    ) -> Notification:
        """Create and deliver a notification."""
        notification = Notification(
            id=uuid4(),
            customer_id=customer_id,
            type=type,
            severity=severity,
            title=title,
            message=message,
        )
        self._notifications.setdefault(customer_id, []).append(notification)

        # Deliver through notifier (if configured).
        if self._notifier is not None:
            self._notifier.notify(
                customer_id=customer_id,
                message=f"[{severity.value.upper()}] {title}: {message}",
                severity=severity.value,
            )

        return notification

    def list_for_customer(
        self, customer_id: str, unread_only: bool = False, limit: int = 50
    ) -> list[Notification]:
        """Return notifications for a customer (most recent first)."""
        notifications = self._notifications.get(customer_id, [])
        if unread_only:
            notifications = [n for n in notifications if not n.read]
        return sorted(notifications, key=lambda n: n.created_at, reverse=True)[:limit]

    def mark_read(self, *, customer_id: str, notification_id: UUID) -> bool:
        """Mark a notification as read."""
        notifications = self._notifications.get(customer_id, [])
        for notification in notifications:
            if notification.id == notification_id:
                # dataclass is frozen; create a new instance.
                updated = Notification(
                    id=notification.id,
                    customer_id=notification.customer_id,
                    type=notification.type,
                    severity=notification.severity,
                    title=notification.title,
                    message=notification.message,
                    read=True,
                    created_at=notification.created_at,
                    read_at=datetime.now(timezone.utc),
                )
                idx = notifications.index(notification)
                notifications[idx] = updated
                return True
        return False

    def mark_all_read(self, *, customer_id: str) -> int:
        """Mark all notifications for a customer as read. Returns count."""
        notifications = self._notifications.get(customer_id, [])
        count = 0
        now = datetime.now(timezone.utc)
        for i, notification in enumerate(notifications):
            if not notification.read:
                updated = Notification(
                    id=notification.id,
                    customer_id=notification.customer_id,
                    type=notification.type,
                    severity=notification.severity,
                    title=notification.title,
                    message=notification.message,
                    read=True,
                    created_at=notification.created_at,
                    read_at=now,
                )
                notifications[i] = updated
                count += 1
        return count

    def get_unread_count(self, customer_id: str) -> int:
        """Return the number of unread notifications."""
        notifications = self._notifications.get(customer_id, [])
        return sum(1 for n in notifications if not n.read)
