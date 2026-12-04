"""Log-based notifier adapter.

Writes notifications to the application log. Used in development and
paper trading. Production adapters (email, push, SMS) implement
NotifierPort without changing the application layer.
"""

from __future__ import annotations

import logging

from cati.application.ports import NotifierPort

logger = logging.getLogger("cati.notifications")


class LogNotifier(NotifierPort):
    def notify(self, customer_id: str, message: str, severity: str = "info") -> None:
        record = f"[{severity.upper()}] customer={customer_id}: {message}"
        if severity == "error":
            logger.error(record)
        elif severity == "warn":
            logger.warning(record)
        else:
            logger.info(record)
