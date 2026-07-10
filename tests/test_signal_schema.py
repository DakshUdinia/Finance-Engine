from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.signals.schema import Signal


def _base(**kw):
    d = dict(
        ticker="RELIANCE",
        action="BUY",
        conviction=6,
        p_win=0.6,
        entry_price=100.0,
        stop_price=95.0,
        target_price=110.0,
        horizon_days=10,
    )
    d.update(kw)
    return d


def test_valid_buy():
    s = Signal.model_validate(_base())
    assert s.action == "BUY"


def test_invalid_action():
    with pytest.raises(ValidationError):
        Signal.model_validate(_base(action="HODL"))


def test_buy_side_ordering():
    with pytest.raises(ValidationError):
        Signal.model_validate(_base(stop_price=105, target_price=90))


def test_sell_side_ordering():
    s = Signal.model_validate(_base(action="SELL", stop_price=105, target_price=90))
    assert s.action == "SELL"


def test_p_win_bounds():
    with pytest.raises(ValidationError):
        Signal.model_validate(_base(p_win=1.0))
    with pytest.raises(ValidationError):
        Signal.model_validate(_base(p_win=0.0))


def test_no_signal_action():
    s = Signal.model_validate(_base(action="NO_SIGNAL", stop_price=0, target_price=0))
    assert s.action == "NO_SIGNAL"
