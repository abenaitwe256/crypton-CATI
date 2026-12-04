"""Tests for trading configuration API (Stage 3)."""

from cati.adapters.persistence.inmemory import InMemoryAccountRepository, InMemoryAuditRepository
from cati.api.audit import AuditLogger
from cati.api.authorization import AuthorizationError
from cati.api.trading_config import (
    _customer_id_by_email,
    _customer_registry,
    get_trading_config,
    set_autonomy_mode,
    set_profit_policy,
)
from cati.api.schemas import AutonomyModeUpdate, ProfitHandling, ProfitPolicyUpdate
from cati.domain.accounts import Account, AccountStatus, Balance
from cati.domain.autonomy import AutonomyMode


def _new_repo(customer_id: str, status: AccountStatus = AccountStatus.ACTIVE):
    _customer_registry.clear()
    _customer_id_by_email.clear()
    _customer_registry["a@example.com"] = (customer_id, "hash")
    _customer_id_by_email[customer_id] = "a@example.com"
    repo = InMemoryAccountRepository()
    acct = Account(customer_id=customer_id, status=status)
    acct.balances["USD"] = Balance(currency="USD", total=10000, available=10000, locked=0)
    repo.save(acct)
    return repo


def test_get_and_set_autonomy_mode() -> None:
    repo = _new_repo("cust-000001")
    audit = AuditLogger(InMemoryAuditRepository())

    cfg = get_trading_config(customer_id="cust-000001", repo=repo, audit=audit)
    assert cfg.autonomy_mode == "ai_market_observer"
    assert cfg.live_trading_enabled is False

    updated = set_autonomy_mode(
        AutonomyModeUpdate(mode=AutonomyMode.FULLY_AUTONOMOUS),
        customer_id="cust-000001",
        repo=repo,
        audit=audit,
    )
    assert updated.autonomy_mode == "fully_autonomous"


def test_profit_policy_custom_must_sum_to_100() -> None:
    repo = _new_repo("cust-000001")
    audit = AuditLogger(InMemoryAuditRepository())

    try:
        set_profit_policy(
            ProfitPolicyUpdate(
                handling=ProfitHandling.CUSTOM,
                reinvest_percentage=50,
                reserve_percentage=30,
                withdrawable_percentage=10,  # sums to 90
            ),
            customer_id="cust-000001",
            repo=repo,
            audit=audit,
        )
        assert False, "expected error"
    except Exception:
        pass


def test_profit_policy_valid_custom_applies() -> None:
    repo = _new_repo("cust-000001")
    audit = AuditLogger(InMemoryAuditRepository())

    updated = set_profit_policy(
        ProfitPolicyUpdate(
            handling=ProfitHandling.CUSTOM,
            reinvest_percentage=50,
            reserve_percentage=30,
            withdrawable_percentage=20,
        ),
        customer_id="cust-000001",
        repo=repo,
        audit=audit,
    )
    assert updated.reinvest_percentage == 50
    assert updated.reserve_percentage == 30
    assert updated.withdrawable_percentage == 20


def test_suspended_account_cannot_access_config() -> None:
    repo = _new_repo("cust-000001", status=AccountStatus.SUSPENDED)
    audit = AuditLogger(InMemoryAuditRepository())

    try:
        get_trading_config(customer_id="cust-000001", repo=repo, audit=audit)
        assert False, "expected error for suspended account"
    except Exception:
        pass


def test_customer_match_denies_cross_customer() -> None:
    from cati.api.authorization import require_customer_match

    try:
        require_customer_match("cust-1", "cust-2")
        assert False, "expected AuthorizationError"
    except AuthorizationError:
        pass
