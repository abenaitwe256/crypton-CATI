"""Notification API routes.

Endpoints for listing, marking read, and getting unread count of customer
notifications. All endpoints are backend-enforced and scoped to the
authenticated customer.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from cati.api.dependencies import get_current_customer_id, get_notifier
from cati.application.notifications import NotificationService

router = APIRouter(prefix="/v1", tags=["notifications"])

_notification_services: dict[str, NotificationService] = {}


def _get_notification_service(notifier=Depends(get_notifier)) -> NotificationService:
    """Get or create the notification service singleton."""
    if "default" not in _notification_services:
        _notification_services["default"] = NotificationService(notifier=notifier)
    return _notification_services["default"]


@router.get("/notifications")
def list_notifications(
    unread_only: bool = False,
    limit: int = 50,
    customer_id: str = Depends(get_current_customer_id),
    service: NotificationService = Depends(_get_notification_service),
) -> list[dict]:
    """List notifications for the authenticated customer."""
    notifications = service.list_for_customer(
        customer_id=customer_id, unread_only=unread_only, limit=limit
    )
    return [
        {
            "id": str(n.id),
            "type": n.type.value,
            "severity": n.severity.value,
            "title": n.title,
            "message": n.message,
            "read": n.read,
            "created_at": n.created_at.isoformat(),
            "read_at": n.read_at.isoformat() if n.read_at else None,
        }
        for n in notifications
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: UUID,
    customer_id: str = Depends(get_current_customer_id),
    service: NotificationService = Depends(_get_notification_service),
) -> dict:
    """Mark a notification as read."""
    success = service.mark_read(customer_id=customer_id, notification_id=notification_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="notification not found",
        )
    return {"status": "marked_read"}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    customer_id: str = Depends(get_current_customer_id),
    service: NotificationService = Depends(_get_notification_service),
) -> dict:
    """Mark all notifications for the customer as read."""
    count = service.mark_all_read(customer_id=customer_id)
    return {"status": "marked_read", "count": count}


@router.get("/notifications/unread-count")
def get_unread_count(
    customer_id: str = Depends(get_current_customer_id),
    service: NotificationService = Depends(_get_notification_service),
) -> dict:
    """Return the number of unread notifications."""
    count = service.get_unread_count(customer_id=customer_id)
    return {"unread_count": count}
