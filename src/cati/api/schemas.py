"""Pydantic request/response schemas for the CATI API.

All schemas are server-side only. No API secrets or sensitive values are
exposed in responses.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from cati.domain.autonomy import AutonomyMode
from cati.domain.profit_policy import ProfitHandling


class CustomerRegister(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class CustomerLogin(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 — fixed scheme identifier, not a secret


class CustomerProfile(BaseModel):
    id: str
    email: str
    created_at: datetime


class AutonomyModeUpdate(BaseModel):
    mode: AutonomyMode


class ProfitPolicyUpdate(BaseModel):
    handling: ProfitHandling
    reinvest_percentage: int = Field(ge=0, le=100)
    reserve_percentage: int = Field(ge=0, le=100)
    withdrawable_percentage: int = Field(ge=0, le=100)


class TradingConfig(BaseModel):
    customer_id: str
    autonomy_mode: AutonomyMode
    profit_handling: ProfitHandling
    reinvest_percentage: int
    reserve_percentage: int
    withdrawable_percentage: int
    live_trading_enabled: bool


class AuditEvent(BaseModel):
    customer_id: str
    action: str
    details: dict
    outcome: str
    timestamp: datetime


class HealthResponse(BaseModel):
    status: str
    live_trading_enabled: bool
    version: str = "0.1.0"
