"""Append-only audit logging.

Every authorization decision, order intent, execution, risk evaluation, and
configuration change is recorded server-side. Audit records are write-once
and never exposed for modification through the API.
"""

from __future__ import annotations

from typing import Optional

from cati.application.ports import AuditRepository


class AuditLogger:
    """Server-side audit logger backed by an append-only repository."""

    def __init__(self, repo: AuditRepository) -> None:
        self._repo = repo

    def log(
        self,
        customer_id: str,
        action: str,
        details: Optional[dict] = None,
        outcome: str = "success",
    ) -> None:
        self._repo.append(
            customer_id=customer_id,
            action=action,
            details=details or {},
            outcome=outcome,
        )

    def list_for_customer(self, customer_id: str, limit: int = 100) -> list[dict]:
        return self._repo.list_for_customer(customer_id, limit=limit)
