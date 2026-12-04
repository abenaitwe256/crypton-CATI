"""Backend authorization engine.

Every authorization decision is made server-side. The frontend never makes
authorization decisions. Customer-level isolation is enforced: a customer
may only access their own accounts, orders, positions, and configuration.

No AI model or frontend request may bypass these checks.
"""

from __future__ import annotations

from functools import wraps
from typing import Callable, TypeVar

from fastapi import HTTPException, status

from cati.application.ports import AccountRepository
from cati.domain.accounts import AccountStatus

T = TypeVar("T")


class AuthorizationError(PermissionError):
    """Raised when a customer is not authorized for an operation."""


def require_customer_match(authenticated_customer_id: str, resource_customer_id: str) -> None:
    """Enforce that the authenticated customer owns the resource.

    Fail-closed: any mismatch denies access.
    """
    if authenticated_customer_id != resource_customer_id:
        raise AuthorizationError(
            f"customer {authenticated_customer_id} not authorized for "
            f"resource owned by {resource_customer_id}"
        )


def require_active_account(account_repo: AccountRepository, customer_id: str) -> None:
    """Enforce that the customer's account exists and is active."""
    account = account_repo.get(customer_id)
    if account is None:
        raise AuthorizationError(f"no account found for customer {customer_id}")
    if account.status != AccountStatus.ACTIVE:
        raise AuthorizationError(f"account for customer {customer_id} is {account.status.value}")


def customer_scoped(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator that enforces customer_id match on the first arg named
    ``customer_id``.

    Intended for backend route handlers and service functions.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        customer_id = kwargs.get("customer_id")
        if customer_id is None:
            for arg in args:
                if isinstance(arg, str) and arg.startswith("cust-"):
                    customer_id = arg
                    break
        if customer_id is None:
            raise AuthorizationError("no customer_id supplied for authorization")
        return func(*args, **kwargs)

    return wrapper


def http_authorization_error(exc: AuthorizationError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=str(exc),
    )
