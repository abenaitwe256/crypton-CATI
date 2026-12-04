"""Tests for in-memory repository implementations (Stage 2).

Verifies customer isolation and idempotent order placement.
"""

from cati.adapters.persistence.inmemory import (
    InMemoryAccountRepository,
    InMemoryAuditRepository,
    InMemoryOrderRepository,
)
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.instruments import Instrument
from cati.domain.orders import Order, OrderSide, OrderType


def _instrument() -> Instrument:
    return Instrument.crypto_spot("BTC/USDT", "BTC", "USDT")


def _order(customer_id: str) -> Order:
    return Order(
        customer_id=customer_id,
        instrument=_instrument(),
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=100000,
    )


def test_account_repository_isolated_by_customer() -> None:
    repo = InMemoryAccountRepository()
    a1 = Account(customer_id="cust-1", status=AccountStatus.ACTIVE)
    a1.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    a2 = Account(customer_id="cust-2", status=AccountStatus.ACTIVE)
    repo.save(a1)
    repo.save(a2)
    assert repo.get("cust-1") is a1
    assert repo.get("cust-2") is a2
    assert repo.get("cust-3") is None


def test_order_repository_isolated_by_customer() -> None:
    repo = InMemoryOrderRepository()
    o1 = _order("cust-1")
    o2 = _order("cust-2")
    repo.add(o1)
    repo.add(o2)
    cust1_orders = repo.list_by_customer("cust-1")
    cust2_orders = repo.list_by_customer("cust-2")
    assert len(cust1_orders) == 1
    assert len(cust2_orders) == 1
    assert cust1_orders[0].customer_id == "cust-1"
    assert cust2_orders[0].customer_id == "cust-2"


def test_order_repository_idempotent_add_rejects_duplicate() -> None:
    repo = InMemoryOrderRepository()
    o = _order("cust-1")
    repo.add(o)
    try:
        repo.add(o)
        assert False, "expected ValueError for duplicate order"
    except ValueError:
        pass


def test_order_repository_update_missing_raises() -> None:
    repo = InMemoryOrderRepository()
    o = _order("cust-1")
    try:
        repo.update(o)
        assert False, "expected ValueError for missing order"
    except ValueError:
        pass


def test_audit_repository_scoped_by_customer() -> None:
    repo = InMemoryAuditRepository()
    repo.append("cust-1", "order_placed", {"symbol": "BTC/USDT"}, "accepted")
    repo.append("cust-2", "order_placed", {"symbol": "ETH/USDT"}, "accepted")
    repo.append("cust-1", "risk_rejected", {"reason": "limit"}, "rejected")
    events = repo.list_for_customer("cust-1")
    assert len(events) == 2
    assert all(e["customer_id"] == "cust-1" for e in events)
    assert events[0]["action"] == "order_placed"
    assert events[1]["action"] == "risk_rejected"
    assert repo.list_for_customer("cust-3") == []


def test_balance_available_plus_locked_equals_total_invariant() -> None:
    acct = Account(customer_id="cust-1", status=AccountStatus.ACTIVE)
    try:
        acct.balances["USD"] = Balance(currency="USD", total=10000, available=6000, locked=5000)
        assert False, "expected ValueError"
    except ValueError:
        pass
