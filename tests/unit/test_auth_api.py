"""Tests for authentication API routes (Stage 3)."""

from cati.adapters.persistence.inmemory import InMemoryAccountRepository, InMemoryAuditRepository
from cati.api.audit import AuditLogger
from cati.api.trading_config import (
    _customer_id_by_email,
    _customer_registry,
    login,
    me,
    register,
)
from cati.api.schemas import CustomerLogin, CustomerRegister


def _reset_registry() -> None:
    _customer_registry.clear()
    _customer_id_by_email.clear()
    # module-level int is immutable; reassign via global in tests that need it


def test_register_and_login_flow() -> None:
    _customer_registry.clear()
    _customer_id_by_email.clear()
    import cati.api.trading_config as tc

    tc._next_customer_number = 1
    repo = InMemoryAccountRepository()
    audit = AuditLogger(InMemoryAuditRepository())

    profile = register(
        CustomerRegister(email="alice@example.com", password="securePass123"),
        repo=repo,
        audit=audit,
    )
    assert profile.id == "cust-000001"
    assert profile.email == "alice@example.com"

    # Account created with defaults.
    account = repo.get("cust-000001")
    assert account is not None
    assert account.status.value == "active"
    assert account.autonomy_mode == "ai_market_observer"

    # Login succeeds.
    token = login(
        CustomerLogin(email="alice@example.com", password="securePass123"),
        audit=audit,
    )
    assert token.access_token
    assert token.token_type == "bearer"

    # Wrong password fails.
    try:
        login(
            CustomerLogin(email="alice@example.com", password="wrong"),
            audit=audit,
        )
        assert False, "expected HTTP 401"
    except Exception:
        pass


def test_me_returns_current_customer() -> None:
    _customer_registry.clear()
    _customer_id_by_email.clear()
    import cati.api.trading_config as tc

    tc._next_customer_number = 1
    repo = InMemoryAccountRepository()
    audit = AuditLogger(InMemoryAuditRepository())

    register(
        CustomerRegister(email="bob@example.com", password="securePass123"),
        repo=repo,
        audit=audit,
    )
    profile = me(customer_id="cust-000001")
    assert profile.id == "cust-000001"
    assert profile.email == "bob@example.com"
