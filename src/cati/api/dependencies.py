"""Dependency injection for API routes.

Wires repositories, broker, market data, and audit logger into route
handlers. In production these are swapped for PostgreSQL and live broker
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
from cati.api.audit import AuditLogger
from cati.api.auth import decode_access_token

_NOTIFIER = LogNotifier()

_ACCOUNTS = InMemoryAccountRepository()
_ORDERS = InMemoryOrderRepository()
_AUDIT = InMemoryAuditRepository()
_MARKET = SimulatedMarketData({}, lambda: datetime.now(timezone.utc))
_BROKER = PaperBroker(_MARKET)
_AUDIT_LOGGER = AuditLogger(_AUDIT)


def get_account_repo():
    return _ACCOUNTS


def get_order_repo():
    return _ORDERS


def get_audit_repo():
    return _AUDIT


def get_broker():
    return _BROKER


def get_market_data():
    return _MARKET


def get_notifier():
    return _NOTIFIER


def get_audit_logger():
    return _AUDIT_LOGGER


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
