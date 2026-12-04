"""CATI FastAPI application.

Wires together authentication, authorization, audit logging, and trading
configuration routes. All privileged decisions are validated server-side.
Live trading is disabled by default (see config.live_trading_enabled).
"""

from __future__ import annotations

from fastapi import FastAPI

from cati.api.trading_config import router as trading_config_router

app = FastAPI(
    title="CRYPTON CATI API",
    description="CRYPTON AI Trading Intelligence — simulation/paper trading backend",
    version="0.1.0",
)

app.include_router(trading_config_router)


@app.get("/health", tags=["health"])
def health():
    from cati.config import settings

    return {
        "status": "ok",
        "live_trading_enabled": settings.live_trading_enabled,
        "version": "0.1.0",
    }
