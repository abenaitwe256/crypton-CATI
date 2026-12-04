"""Unit tests for trading autonomy modes (Requirement 1)."""

from cati.domain.autonomy import (
    AutonomyMode,
    capabilities_for,
    MODE_CAPABILITIES,
)


def test_all_four_modes_defined() -> None:
    assert set(AutonomyMode) == {
        AutonomyMode.AI_MARKET_OBSERVER,
        AutonomyMode.AI_ASSISTED,
        AutonomyMode.SEMI_AUTONOMOUS,
        AutonomyMode.FULLY_AUTONOMOUS,
    }


def test_observer_cannot_trade() -> None:
    caps = capabilities_for(AutonomyMode.AI_MARKET_OBSERVER)
    assert caps.can_view_market_data
    assert caps.can_receive_ai_signals
    assert not caps.can_place_manual_orders
    assert not caps.can_execute_ai_orders_without_approval


def test_assisted_can_place_manual_and_approve_ai() -> None:
    caps = capabilities_for(AutonomyMode.AI_ASSISTED)
    assert caps.can_place_manual_orders
    assert caps.can_approve_ai_orders
    assert not caps.can_execute_ai_orders_without_approval


def test_semi_autonomous_requires_approval() -> None:
    caps = capabilities_for(AutonomyMode.SEMI_AUTONOMOUS)
    assert caps.can_receive_ai_signals
    assert caps.can_approve_ai_orders
    assert not caps.can_execute_ai_orders_without_approval


def test_fully_autonomous_executes_without_approval() -> None:
    caps = capabilities_for(AutonomyMode.FULLY_AUTONOMOUS)
    assert caps.can_execute_ai_orders_without_approval
    assert not caps.can_place_manual_orders


def test_no_mode_has_withdraw_permission() -> None:
    """Requirement: exchange keys must not have withdrawal permissions."""
    for mode, caps in MODE_CAPABILITIES.items():
        assert not caps.can_withdraw, f"{mode} should not allow withdraw"


def test_capabilities_are_immutable() -> None:
    caps = capabilities_for(AutonomyMode.AI_ASSISTED)
    try:
        caps.can_place_manual_orders = True  # type: ignore[misc]
        assert False, "expected FrozenInstanceError"
    except Exception:
        pass
