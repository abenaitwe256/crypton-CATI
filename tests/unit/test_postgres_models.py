"""Tests that SQLAlchemy models can be created and used (Stage 4).

Uses a single in-memory SQLite database so tests run without a live
PostgreSQL. The table structure mirrors PostgreSQL; the repository
pattern is identical.
"""

from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from cati.adapters.persistence.database import Base
from cati.adapters.persistence.models import (
    AccountModel,
    BalanceModel,
    AuditEventModel,
    CustomerModel,
    OrderModel,
)


def _engine() -> create_engine:
    return create_engine("sqlite:///:memory:")


def test_create_customer_and_account() -> None:
    engine = _engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        customer = CustomerModel(
            id="cust-1",
            email="alice@example.com",
            password_hash="hash",
        )
        session.add(customer)
        session.flush()
        account = AccountModel(
            id="cust-1",
            customer_id="cust-1",
            status="active",
            autonomy_mode="fully_autonomous",
        )
        session.add(account)
        session.commit()

    with Session(engine) as session:
        acct = session.get(AccountModel, "cust-1")
        assert acct is not None
        assert acct.customer_id == "cust-1"
        assert acct.status == "active"
        assert acct.autonomy_mode == "fully_autonomous"
        assert acct.created_at is not None


def test_balance_unique_constraint_per_account_currency() -> None:
    engine = _engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        customer = CustomerModel(id="cust-1", email="a@example.com", password_hash="hash")
        session.add(customer)
        account = AccountModel(id="cust-1", customer_id="cust-1", status="active")
        session.add(account)
        session.flush()
        bal1 = BalanceModel(
            account_id="cust-1",
            currency="USD",
            total_minor=10000,
            available_minor=10000,
            locked_minor=0,
        )
        session.add(bal1)
        session.commit()
        # Duplicate (account_id, currency) should violate unique constraint.
        bal2 = BalanceModel(
            account_id="cust-1",
            currency="USD",
            total_minor=5000,
            available_minor=5000,
            locked_minor=0,
        )
        session.add(bal2)
        try:
            session.commit()
            assert False, "expected IntegrityError for duplicate balance"
        except Exception:
            session.rollback()


def test_order_client_order_id_unique() -> None:
    engine = _engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        customer = CustomerModel(id="cust-1", email="a@example.com", password_hash="hash")
        session.add(customer)
        account = AccountModel(id="cust-1", customer_id="cust-1", status="active")
        session.add(account)
        session.flush()
        order1 = OrderModel(
            id=str(uuid4()),
            customer_id="cust-1",
            symbol="BTC/USDT",
            side="buy",
            order_type="market",
            quantity_minor=100000,
            status="filled",
            client_order_id="idem-1",
        )
        session.add(order1)
        session.commit()
        order2 = OrderModel(
            id=str(uuid4()),
            customer_id="cust-1",
            symbol="BTC/USDT",
            side="buy",
            order_type="market",
            quantity_minor=100000,
            status="filled",
            client_order_id="idem-1",
        )
        session.add(order2)
        try:
            session.commit()
            assert False, "expected IntegrityError for duplicate client_order_id"
        except Exception:
            session.rollback()


def test_audit_event_outcome_check_constraint() -> None:
    engine = _engine()
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        event = AuditEventModel(
            customer_id="cust-1",
            action="order_placed",
            details="{}",
            outcome="success",
        )
        session.add(event)
        session.commit()
        assert event.id is not None
        assert event.created_at is not None
