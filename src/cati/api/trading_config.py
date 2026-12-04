"""Customer trading configuration API.

Endpoints for authentication, autonomy mode, and profit policy. All writes
are backend-enforced, audit-logged, and scoped to the authenticated
customer. Live trading remains disabled until explicitly approved
(config flag).
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from cati.adapters.persistence.inmemory import InMemoryAccountRepository
from cati.api.auth import create_access_token, hash_password, verify_password
from cati.api.authorization import (
    require_active_account,
    require_customer_match,
)
from cati.api.dependencies import (
    get_account_repo,
    get_audit_logger,
    get_current_customer_id,
)
from cati.api.schemas import (
    AutonomyModeUpdate,
    CustomerLogin,
    CustomerProfile,
    CustomerRegister,
    ProfitPolicyUpdate,
    TokenResponse,
    TradingConfig,
)
from cati.config import settings
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.profit_policy import ProfitHandling, ProfitPolicy

router = APIRouter(prefix="/v1", tags=["trading-config"])

# In-memory customer registry keyed by email -> (customer_id, hashed_password)
_customer_registry: dict[str, tuple[str, str]] = {}
_customer_id_by_email: dict[str, str] = {}
_next_customer_number = 1


def _ensure_customer_account(repo: InMemoryAccountRepository, customer_id: str) -> None:
    if repo.get(customer_id) is None:
        account = Account(customer_id=customer_id, status=AccountStatus.ACTIVE)
        account.balances["USD"] = Balance(currency="USD", total=0, available=0, locked=0)
        repo.save(account)


@router.post(
    "/auth/register",
    response_model=CustomerProfile,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: CustomerRegister,
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> CustomerProfile:
    global _next_customer_number
    email = payload.email.lower().strip()
    if email in _customer_registry:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="email already registered",
        )
    customer_id = f"cust-{_next_customer_number:06d}"
    _next_customer_number += 1
    _customer_registry[email] = (customer_id, hash_password(payload.password))
    _customer_id_by_email[customer_id] = email
    _ensure_customer_account(repo, customer_id)
    audit.log(customer_id, "customer_registered", {"email": email}, "success")
    return CustomerProfile(
        id=customer_id,
        email=email,
        created_at=datetime.now(timezone.utc),
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(
    payload: CustomerLogin,
    audit=Depends(get_audit_logger),
) -> TokenResponse:
    email = payload.email.lower().strip()
    record = _customer_registry.get(email)
    if record is None or not verify_password(payload.password, record[1]):
        audit.log("unknown", "login_attempt", {"email": email}, "failure")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid email or password",
        )
    customer_id = record[0]
    audit.log(customer_id, "login", {}, "success")
    return TokenResponse(access_token=create_access_token(customer_id))


@router.get("/auth/me", response_model=CustomerProfile)
def me(
    customer_id: str = Depends(get_current_customer_id),
) -> CustomerProfile:
    email = _customer_id_by_email.get(customer_id, "unknown")
    return CustomerProfile(
        id=customer_id,
        email=email,
        created_at=datetime.now(timezone.utc),
    )


@router.get("/trading/config", response_model=TradingConfig)
def get_trading_config(
    customer_id: str = Depends(get_current_customer_id),
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> TradingConfig:
    require_active_account(repo, customer_id)
    account = repo.get(customer_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")
    audit.log(customer_id, "trading_config_read", {}, "success")
    return _config_for(account, settings.live_trading_enabled)


@router.post("/trading/config/autonomy", response_model=TradingConfig)
def set_autonomy_mode(
    payload: AutonomyModeUpdate,
    customer_id: str = Depends(get_current_customer_id),
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> TradingConfig:
    require_customer_match(customer_id, customer_id)
    require_active_account(repo, customer_id)
    account = repo.get(customer_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")
    old_mode = account.autonomy_mode
    account.autonomy_mode = payload.mode.value
    repo.save(account)
    audit.log(
        customer_id,
        "autonomy_mode_changed",
        {"from": old_mode, "to": payload.mode.value},
        "success",
    )
    return _config_for(account, settings.live_trading_enabled)


@router.post("/trading/config/profit-policy", response_model=TradingConfig)
def set_profit_policy(
    payload: ProfitPolicyUpdate,
    customer_id: str = Depends(get_current_customer_id),
    repo=Depends(get_account_repo),
    audit=Depends(get_audit_logger),
) -> TradingConfig:
    require_customer_match(customer_id, customer_id)
    require_active_account(repo, customer_id)
    account = repo.get(customer_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")

    total = (
        payload.reinvest_percentage + payload.reserve_percentage + payload.withdrawable_percentage
    )
    if payload.handling == ProfitHandling.CUSTOM and total != 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="custom profit policy percentages must sum to 100",
        )

    old_policy = account.profit_policy
    account.profit_policy = ProfitPolicy(
        handling=payload.handling,
        reinvest_percentage=payload.reinvest_percentage,
        reserve_percentage=payload.reserve_percentage,
        withdrawable_percentage=payload.withdrawable_percentage,
    )
    repo.save(account)
    audit.log(
        customer_id,
        "profit_policy_changed",
        {
            "handling": payload.handling.value,
            "reinvest": payload.reinvest_percentage,
            "reserve": payload.reserve_percentage,
            "withdrawable": payload.withdrawable_percentage,
            "old_handling": old_policy.handling.value,
        },
        "success",
    )
    return _config_for(account, settings.live_trading_enabled)


def _config_for(account: Account, live_trading_enabled: bool) -> TradingConfig:
    return TradingConfig(
        customer_id=account.customer_id,
        autonomy_mode=account.autonomy_mode,
        profit_handling=account.profit_policy.handling.value,
        reinvest_percentage=account.profit_policy.reinvest_percentage,
        reserve_percentage=account.profit_policy.reserve_percentage,
        withdrawable_percentage=account.profit_policy.withdrawable_percentage,
        live_trading_enabled=live_trading_enabled,
    )
