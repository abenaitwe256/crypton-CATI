"""Dependency injection for API routes.

Wires repositories, broker, market data, and audit logger into route
handlers. When settings.persistence_backend == "postgres", PostgreSQL
adapters (Stage 4) are used; otherwise in-memory adapters are used for
simulation/paper trading (Stage 2 default).

In production these are swapped for PostgreSQL and live broker
adapters (Stages 4 and 7).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import Header, HTTPException, status

from cati.adapters.exchanges.paper import PaperBroker
from cati.adapters.marketdata.simulated import SimulatedMarketData
from cati.adapters.notifications.log import LogNotifier
from cati.adapters.persistence.inmemory import (
    InMemoryAccountRepository,
    InMemoryAuditRepository,
    InMemoryOrderRepository,
)
from cati.adapters.persistence.postgres import (
    PostgresAccountRepository,
    PostgresAuditRepository,
    PostgresOrderRepository,
)
from cati.api.audit import AuditLogger
from cati.api.auth import decode_access_token
from cati.config import settings

_NOTIFIER = LogNotifier()

_ACCOUNTS = InMemoryAccountRepository()
_ORDERS = InMemoryOrderRepository()
_AUDIT = InMemoryAuditRepository()
_MARKET = SimulatedMarketData({}, lambda: datetime.now(timezone.utc))
_BROKER = PaperBroker(_MARKET)

# PostgreSQL singletons (created lazily when backend == "postgres").
_POSTGRES_ACCOUNTS: PostgresAccountRepository | None = None
_POSTGRES_ORDERS: PostgresOrderRepository | None = None
_POSTGRES_AUDIT: PostgresAuditRepository | None = None


def _postgres_repos():
    """Lazily create PostgreSQL repository singletons."""
    global _POSTGRES_ACCOUNTS, _POSTGRES_ORDERS, _POSTGRES_AUDIT
    if _POSTGRES_ACCOUNTS is None:
        _POSTGRES_ACCOUNTS = PostgresAccountRepository()
        _POSTGRES_ORDERS = PostgresOrderRepository()
        _POSTGRES_AUDIT = PostgresAuditRepository()
    return _POSTGRES_ACCOUNTS, _POSTGRES_ORDERS, _POSTGRES_AUDIT


def get_account_repo():
    if settings.persistence_backend == "postgres":
        return _postgres_repos()[0]
    return _ACCOUNTS


def get_order_repo():
    if settings.persistence_backend == "postgres":
        return _postgres_repos()[1]
    return _ORDERS


def get_audit_repo():
    if settings.persistence_backend == "postgres":
        return _postgres_repos()[2]
    return _AUDIT


def get_broker():
    return _BROKER


def get_market_data():
    return _MARKET


def get_notifier():
    return _NOTIFIER


def get_audit_logger():
    return AuditLogger(get_audit_repo())


def get_current_customer_id(authorization: Optional[str] = Header(None)) -> str:
    """Extract and validate the bearer token, returning the customer_id.

    Fail-closed: missing or invalid token denies the request.
    """
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing or invalid authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization[len("Bearer ") :]
    customer_id = decode_access_token(token)
    if customer_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="token invalid or expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return customer_id
