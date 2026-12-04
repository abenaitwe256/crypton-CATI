"""Unit tests for customer-selectable profit handling (Requirement 3)."""

from cati.domain.profit_policy import ProfitHandling, ProfitPolicy


def test_reinvest_allocates_100_percent() -> None:
    policy = ProfitPolicy(handling=ProfitHandling.REINVEST)
    allocation = policy.allocate(1000)
    assert allocation["reinvest"] == 1000
    assert allocation["reserve"] == 0
    assert allocation["withdrawable"] == 0


def test_protected_reserve_allocates_100_percent() -> None:
    policy = ProfitPolicy(handling=ProfitHandling.PROTECTED_RESERVE)
    allocation = policy.allocate(1000)
    assert allocation["reserve"] == 1000
    assert allocation["reinvest"] == 0
    assert allocation["withdrawable"] == 0


def test_withdrawable_allocates_100_percent() -> None:
    policy = ProfitPolicy(handling=ProfitHandling.WITHDRAWABLE)
    allocation = policy.allocate(1000)
    assert allocation["withdrawable"] == 1000
    assert allocation["reinvest"] == 0
    assert allocation["reserve"] == 0


def test_custom_splits_profit() -> None:
    policy = ProfitPolicy(
        handling=ProfitHandling.CUSTOM,
        reinvest_percentage=50,
        reserve_percentage=30,
        withdrawable_percentage=20,
    )
    allocation = policy.allocate(1000)
    assert allocation["reinvest"] == 500
    assert allocation["reserve"] == 300
    assert allocation["withdrawable"] == 200


def test_custom_must_sum_to_100() -> None:
    try:
        ProfitPolicy(
            handling=ProfitHandling.CUSTOM,
            reinvest_percentage=50,
            reserve_percentage=30,
            withdrawable_percentage=10,  # sums to 90
        )
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_percentages_clamped_0_100() -> None:
    try:
        ProfitPolicy(
            handling=ProfitHandling.REINVEST,
            reinvest_percentage=101,
        )
        assert False, "expected ValueError"
    except ValueError:
        pass
