"""Exchange connection management API.

Endpoints for connecting exchange accounts with read/trade-only API keys.
All key validation is backend-enforced. Withdrawal-enabled keys are rejected.
No API secrets are ever returned to the frontend.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from cati.adapters.exchanges.provider import (
    ExchangeKeyValidator,
    ExchangeProvider,
)
from cati.api.dependencies import get_current_customer_id

router = APIRouter(prefix="/v1", tags=["exchange-connections"])

# In-memory store of exchange connections (customer_id -> connection info).
# In production, credentials would be encrypted and stored server-side.
_connections: dict[str, dict] = {}
_validator = ExchangeKeyValidator()


class ExchangeConnectionRequest(BaseModel):
    provider: ExchangeProvider
    account_id: str = Field(min_length=1, max_length=128)
    key_id: str = Field(
        min_length=1, max_length=128, description="API key identifier (not the secret)"
    )
    key_permissions: dict = Field(
        description="Declared key permissions: can_read, can_trade, can_withdraw, can_margin, can_futures"
    )


class ExchangeConnectionResponse(BaseModel):
    provider: str
    account_id: str
    key_id: str
    capabilities: list[str]
    is_active: bool
    can_withdraw: bool


class ConnectionValidationResponse(BaseModel):
    valid: bool
    reason: str
    has_withdrawal_permission: bool
    permitted_capabilities: list[str]


@router.post(
    "/exchange-connections/validate",
    response_model=ConnectionValidationResponse,
)
def validate_connection(
    payload: ExchangeConnectionRequest,
    customer_id: str = Depends(get_current_customer_id),
) -> ConnectionValidationResponse:
    """Validate exchange API key permissions before connecting.

    Rejects keys with withdrawal permission. Only read/trade-only keys
    are accepted. Margin/futures require separate authorization.
    """
    result = _validator.validate(
        provider=payload.provider,
        key_permissions=payload.key_permissions,
    )
    return ConnectionValidationResponse(
        valid=result.valid,
        reason=result.reason,
        has_withdrawal_permission=result.has_withdrawal_permission,
        permitted_capabilities=[c.value for c in result.permitted_capabilities],
    )


@router.post(
    "/exchange-connections",
    response_model=ExchangeConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_connection(
    payload: ExchangeConnectionRequest,
    customer_id: str = Depends(get_current_customer_id),
) -> ExchangeConnectionResponse:
    """Connect an exchange account.

    Validates key permissions before accepting the connection.
    Withdrawal-enabled keys are rejected.
    """
    validation = _validator.validate(
        provider=payload.provider,
        key_permissions=payload.key_permissions,
    )
    if not validation.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation.reason,
        )

    _connections[customer_id] = {
        "provider": payload.provider,
        "account_id": payload.account_id,
        "key_id": payload.key_id,
        "capabilities": validation.permitted_capabilities,
        "is_active": True,
    }
    return ExchangeConnectionResponse(
        provider=payload.provider.value,
        account_id=payload.account_id,
        key_id=payload.key_id,
        capabilities=[c.value for c in validation.permitted_capabilities],
        is_active=True,
        can_withdraw=False,
    )


@router.get("/exchange-connections", response_model=ExchangeConnectionResponse)
def get_connection(
    customer_id: str = Depends(get_current_customer_id),
) -> ExchangeConnectionResponse:
    """Get the customer's connected exchange account."""
    conn = _connections.get(customer_id)
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="no exchange connection found",
        )
    return ExchangeConnectionResponse(
        provider=conn["provider"].value,
        account_id=conn["account_id"],
        key_id=conn["key_id"],
        capabilities=[c.value for c in conn["capabilities"]],
        is_active=conn["is_active"],
        can_withdraw=False,
    )


@router.delete("/exchange-connections", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(
    customer_id: str = Depends(get_current_customer_id),
) -> None:
    """Disconnect the customer's exchange account."""
    _connections.pop(customer_id, None)
