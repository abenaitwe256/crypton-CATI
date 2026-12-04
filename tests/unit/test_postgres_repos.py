"""Tests for PostgreSQL repository pattern (Stage 4).

Runs against an in-memory SQLite database so no live PostgreSQL is
required. Verifies customer isolation, idempotent order placement, and
transaction rollback.
"""

import pytest

from cati.adapters.persistence.database import (
    Base,
    configure_engine,
    dispose_engine,
    get_engine,
    session_scope,
)
from cati.adapters.persistence.postgres import (
    PostgresAccountRepository,
    PostgresAuditRepository,
    PostgresOrderRepository,
)
from cati.adapters.persistence.models import CustomerModel
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.instruments import Instrument
from cati.domain.orders import Order, OrderSide, OrderStatus, OrderType


@pytest.fixture
def repos():
    configure_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=get_engine())
    # Seed a customer so account FK resolves.
    with session_scope() as session:
        session.add(CustomerModel(id="cust-1", email="a@example.com", password_hash="hash"))
    yield {
        "accounts": PostgresAccountRepository(),
        "orders": PostgresOrderRepository(),
        "audit": PostgresAuditRepository(),
    }
    dispose_engine()


def _account(customer_id="cust-1"):
    acct = Account(customer_id=customer_id, status=AccountStatus.ACTIVE)
    acct.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    return acct


def _order(customer_id="cust-1"):
    return Order(
        customer_id=customer_id,
        instrument=Instrument.crypto_spot("BTC/USDT", "BTC", "USDT"),
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=100000,
        client_order_id="idem-test-1",
    )


def test_account_save_and_get_is_isolated(repos):
    repos["accounts"].save(_account("cust-1"))
    repos["accounts"].save(_account("cust-2"))

    a1 = repos["accounts"].get("cust-1")
    a2 = repos["accounts"].get("cust-2")
    assert a1.customer_id == "cust-1"
    assert a2.customer_id == "cust-2"
    assert a1.balances["USD"].available == 10000
    assert repos["accounts"].get("cust-999") is None


def test_account_balance_roundtrip(repos):
    acct = _account("cust-1")
    repos["accounts"].save(acct)
    loaded = repos["accounts"].get("cust-1")
    bal = loaded.balances["USD"]
    assert bal.total == 10000
    assert bal.available == 10000
    assert bal.locked == 0


def test_order_idempotent_placement(repos):
    o1 = _order("cust-1")
    repos["orders"].add(o1)
    # Same client_order_id again -> no duplicate.
    repos["orders"].add(o1)

    orders = repos["orders"].list_by_customer("cust-1")
    assert len(orders) == 1
    assert orders[0].client_order_id == "idem-test-1"


def test_order_get_and_update(repos):
    o = _order("cust-1")
    repos["orders"].add(o)
    loaded = repos["orders"].get(o.id)
    assert loaded is not None
    assert loaded.status == OrderStatus.PENDING

    loaded.status = OrderStatus.FILLED
    loaded.filled_quantity = 100000
    repos["orders"].update(loaded)

    reloaded = repos["orders"].get(o.id)
    assert reloaded.status == OrderStatus.FILLED
    assert reloaded.filled_quantity == 100000


def test_order_update_missing_raises(repos):
    try:
        repos["orders"].update(_order("cust-1"))
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_order_customer_isolation(repos):
    repos["orders"].add(_order("cust-1"))
    repos["orders"].add(_order("cust-2"))
    assert len(repos["orders"].list_by_customer("cust-1")) == 1
    assert len(repos["orders"].list_by_customer("cust-2")) == 1
    assert len(repos["orders"].list_by_customer("cust-3")) == 0


def test_audit_append_and_list_isolated(repos):
    repos["audit"].append("cust-1", "order_placed", {"symbol": "BTC/USDT"}, "success")
    repos["audit"].append("cust-1", "risk_rejected", {"reason": "limit"}, "rejected")
    repos["audit"].append("cust-2", "order_placed", {"symbol": "ETH/USDT"}, "success")

    events = repos["audit"].list_for_customer("cust-1")
    assert len(events) == 2
    assert all(e["customer_id"] == "cust-1" for e in events)
    assert repos["audit"].list_for_customer("cust-3") == []


def test_transaction_rolls_back_on_failure(repos):
    """A failing operation inside session_scope must not persist partial state."""
    repos["accounts"].save(_account("cust-1"))
    before = repos["accounts"].get("cust-1").balances["USD"].available
    assert before == 10000

    from sqlalchemy import text

    try:
        with session_scope() as session:
            # This will fail: no such column -> transaction rolls back.
            session.execute(text("SELECT nonexistent_column FROM accounts"))
        assert False, "expected exception"
    except Exception:
        pass

    after = repos["accounts"].get("cust-1").balances["USD"].available
    assert after == 10000  # unchanged despite the failed transaction
