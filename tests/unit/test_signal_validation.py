"""Tests for signal validation (Stage 5)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from cati.application.analysis.signals import (
    Signal,
    SignalConfidence,
    SignalDecision,
)
from cati.application.analysis.validation import (
    SignalValidator,
    ValidationConfig,
)


def _signal(
    decision: SignalDecision = SignalDecision.BUY,
    position_size: Decimal = Decimal("0.001"),
    data_freshness_seconds: int = 5,
    capital_required: Decimal = Decimal("500.00"),
    stop_loss: Decimal | None = Decimal("59000.00"),
    take_profit: Decimal | None = Decimal("61000.00"),
    risk_reward_ratio: Decimal = Decimal("2.0"),
    confidence: SignalConfidence = SignalConfidence.HIGH,
    expired: bool = False,
) -> Signal:
    expires_at = None
    if expired:
        expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    return Signal(
        customer_id="cust-1",
        symbol="BTC/USDT",
        exchange="simulated",
        account_id="acc-1",
        decision=decision,
        entry_price=Decimal("60000.00"),
        stop_loss=stop_loss,
        take_profit=take_profit,
        position_size=position_size,
        capital_required=capital_required,
        risk_reward_ratio=risk_reward_ratio,
        confidence=confidence,
        data_freshness_seconds=data_freshness_seconds,
        expires_at=expires_at,
    )


def test_valid_signal_passes() -> None:
    validator = SignalValidator()
    result = validator.validate(signal=_signal(), available_capital_minor=1000000)
    assert result.valid is True
    assert len(result.rejected_reasons) == 0


def test_no_trade_signal_valid() -> None:
    validator = SignalValidator()
    result = validator.validate(
        signal=_signal(decision=SignalDecision.NO_TRADE, position_size=Decimal("0")),
        available_capital_minor=1000000,
    )
    assert result.valid is True


def test_stale_data_rejected() -> None:
    validator = SignalValidator()
    result = validator.validate(
        signal=_signal(data_freshness_seconds=120),
        available_capital_minor=1000000,
    )
    assert result.valid is False
    assert any("stale" in r.lower() for r in result.rejected_reasons)


def test_expired_signal_rejected() -> None:
    validator = SignalValidator()
    result = validator.validate(
        signal=_signal(expired=True),
        available_capital_minor=1000000,
    )
    assert result.valid is False
    assert any("expired" in r.lower() for r in result.rejected_reasons)


def test_missing_stop_loss_rejected() -> None:
    validator = SignalValidator(ValidationConfig(require_stop_loss=True))
    result = validator.validate(
        signal=_signal(stop_loss=None),
        available_capital_minor=1000000,
    )
    assert result.valid is False
    assert any("stop-loss" in r.lower() for r in result.rejected_reasons)


def test_position_too_large_rejected() -> None:
    validator = SignalValidator(ValidationConfig(max_position_pct_of_capital=1.0))
    # capital_required 500 on 1000 available = 50% > 1% limit
    result = validator.validate(
        signal=_signal(capital_required=Decimal("500.00")),
        available_capital_minor=100000,  # 1,000.00
    )
    assert result.valid is False
    assert any("% of capital" in r for r in result.rejected_reasons)


def test_low_confidence_rejected_when_medium_required() -> None:
    validator = SignalValidator(ValidationConfig(min_confidence="medium"))
    result = validator.validate(
        signal=_signal(confidence=SignalConfidence.LOW),
        available_capital_minor=1000000,
    )
    assert result.valid is False
    assert any("confidence" in r.lower() for r in result.rejected_reasons)


def test_high_confidence_passes_medium_required() -> None:
    validator = SignalValidator(ValidationConfig(min_confidence="medium"))
    result = validator.validate(
        signal=_signal(confidence=SignalConfidence.HIGH),
        available_capital_minor=1000000,
    )
    assert result.valid is True
