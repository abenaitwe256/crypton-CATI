"""Tests for the backend authorization engine (Stage 3)."""

from cati.adapters.persistence.inmemory import InMemoryAccountRepository
from cati.api.authorization import (
    AuthorizationError,
    http_authorization_error,
    require_active_account,
    require_customer_match,
)
from cati.domain.accounts import Account, AccountStatus


def test_customer_match_passes_for_owner() -> None:
    require_customer_match("cust-1", "cust-1")


def test_customer_match_denies_non_owner() -> None:
    try:
        require_customer_match("cust-1", "cust-2")
        assert False, "expected AuthorizationError"
    except AuthorizationError:
        pass


def test_active_account_passes() -> None:
    repo = InMemoryAccountRepository()
    repo.save(Account(customer_id="cust-1", status=AccountStatus.ACTIVE))
    require_active_account(repo, "cust-1")


def test_missing_account_denied() -> None:
    repo = InMemoryAccountRepository()
    try:
        require_active_account(repo, "cust-999")
        assert False, "expected AuthorizationError"
    except AuthorizationError:
        pass


def test_suspended_account_denied() -> None:
    repo = InMemoryAccountRepository()
    repo.save(Account(customer_id="cust-1", status=AccountStatus.SUSPENDED))
    try:
        require_active_account(repo, "cust-1")
        assert False, "expected AuthorizationError"
    except AuthorizationError:
        pass


def test_http_authorization_error_status() -> None:
    exc = http_authorization_error(AuthorizationError("denied"))
    assert exc.status_code == 403
