"""Dashboard API routes.

Endpoints for portfolio summary, positions, trade history, and signals.
All endpoints are backend-enforced and scoped to the authenticated customer.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from cati.api.dependencies import (
    get_account_repo,
    get_audit_logger,
    get_broker,
    get_current_customer_id,
)

router = APIRouter(prefix="/v1", tags=["dashboard"])


@router.get("/dashboard/portfolio")
def get_portfolio(
    customer_id: str = Depends(get_current_customer_id),
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> dict:
    """Return portfolio summary for the customer."""
    account = repo.get(customer_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")
    audit.log(customer_id, "portfolio_read", {}, "success")
    balances = {
        currency: {
            "total": b.total,
            "available": b.available,
            "locked": b.locked,
        }
        for currency, b in account.balances.items()
    }
    return {
        "customer_id": customer_id,
        "balances": balances,
        "autonomy_mode": account.autonomy_mode,
        "profit_handling": account.profit_policy.handling.value,
        "reinvest_percentage": account.profit_policy.reinvest_percentage,
        "reserve_percentage": account.profit_policy.reserve_percentage,
        "withdrawable_percentage": account.profit_policy.withdrawable_percentage,
    }


@router.get("/dashboard/positions")
def get_positions(
    customer_id: str = Depends(get_current_customer_id),
    broker=Depends(get_broker),
    audit=Depends(get_audit_logger),
) -> dict:
    """Return open positions for the customer."""
    positions = broker.get_positions(customer_id)
    audit.log(customer_id, "positions_read", {"count": len(positions)}, "success")
    return {
        "customer_id": customer_id,
        "positions": [
            {
                "symbol": p.get("symbol", ""),
                "side": p.get("side", ""),
                "quantity": p.get("quantity", 0),
                "entry_price": p.get("entry_price", 0),
            }
            for p in positions
        ],
    }


@router.get("/dashboard/trade-history")
def get_trade_history(
    customer_id: str = Depends(get_current_customer_id),
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> dict:
    """Return trade history for the customer."""
    account = repo.get(customer_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")
    audit.log(customer_id, "trade_history_read", {}, "success")
    return {
        "customer_id": customer_id,
        "trades": [],
        "note": "Trade history requires exchange provider integration (Stage 7+)",
    }


@router.get("/dashboard/signals")
def get_signals(
    customer_id: str = Depends(get_current_customer_id),
    audit=Depends(get_audit_logger),
) -> dict:
    """Return recent signals for the customer."""
    audit.log(customer_id, "signals_read", {}, "success")
    return {
        "customer_id": customer_id,
        "signals": [],
        "note": "Signal history requires intelligence engine persistence (Stage 5+)",
    }
