"""Tests for the append-only audit logger (Stage 3)."""

from cati.adapters.persistence.inmemory import InMemoryAuditRepository
from cati.api.audit import AuditLogger


def test_audit_append_and_list_scoped_by_customer() -> None:
    repo = InMemoryAuditRepository()
    logger = AuditLogger(repo)

    logger.log("cust-1", "order_placed", {"symbol": "BTC/USDT"}, "success")
    logger.log("cust-1", "risk_rejected", {"reason": "limit"}, "rejected")
    logger.log("cust-2", "order_placed", {"symbol": "ETH/USDT"}, "success")

    events = logger.list_for_customer("cust-1")
    assert len(events) == 2
    assert all(e["customer_id"] == "cust-1" for e in events)
    assert events[0]["action"] == "order_placed"
    assert events[1]["action"] == "risk_rejected"
    assert events[1]["outcome"] == "rejected"

    assert logger.list_for_customer("cust-3") == []
