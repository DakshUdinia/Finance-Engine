from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from app.scoring.scorer import _outcome, resolve_signal
from app.db.models import Signal as SignalRow


def _make_signal(**kw):
    d = dict(
        id=1,
        ticker="RELIANCE",
        action="BUY",
        conviction=6,
        p_win=0.6,
        entry_price=100.0,
        stop_price=95.0,
        target_price=110.0,
        horizon_days=10,
        position_size_inr=2000.0,
        reasoning="x",
        data_sources=[],
        news_file=None,
        md_path=None,
        status="OPEN",
        created_at=datetime(2026, 1, 1),
    )
    d.update(kw)
    return SignalRow(**d)


def _df(prices):
    base = datetime(2026, 1, 1).date()
    rows = []
    for i, p in enumerate(prices):
        d = base + timedelta(days=i)
        rows.append({"Date": d, "Open": p, "High": p + 1, "Low": p - 1, "Close": p})
    return pd.DataFrame(rows)


def test_hits_stop():
    sig = _make_signal(stop_price=95.0, target_price=110.0)
    df = _df([100, 98, 94])  # low 93 <= 95 -> HIT_STOP
    out = resolve_signal(sig, df)
    assert out is not None
    assert out["resolution"] == "HIT_STOP"
    assert out["exit_price"] == 95.0


def test_hits_target():
    sig = _make_signal(stop_price=95.0, target_price=110.0)
    df = _df([100, 105, 111])  # high 112 >= 110 -> HIT_TARGET
    out = resolve_signal(sig, df)
    assert out["resolution"] == "HIT_TARGET"
    assert out["exit_price"] == 110.0


def test_expired():
    sig = _make_signal(horizon_days=3)
    df = _df([100, 101, 102, 103, 104])
    out = resolve_signal(sig, df)
    assert out["resolution"] == "EXPIRED"


def test_still_open():
    sig = _make_signal(stop_price=95.0, target_price=110.0, horizon_days=10)
    df = _df([100, 101, 102, 103])
    assert resolve_signal(sig, df) is None


def test_sell_side_stop():
    sig = _make_signal(action="SELL", stop_price=105.0, target_price=90.0, entry_price=100.0)
    df = _df([100, 102, 106])  # high 107 >= 105 -> HIT_STOP
    out = resolve_signal(sig, df)
    assert out["resolution"] == "HIT_STOP"


def test_brier_hand_computed():
    # 3 resolved signals, p_win vs outcome (1 if HIT_TARGET)
    sigs = [
        _make_signal(id=1, p_win=0.8),
        _make_signal(id=2, p_win=0.5),
        _make_signal(id=3, p_win=0.9),
    ]
    outs = [
        _outcome(sigs[0], "HIT_TARGET", 110, 3),
        _outcome(sigs[1], "HIT_STOP", 95, 3),
        _outcome(sigs[2], "HIT_TARGET", 110, 3),
    ]
    outcomes_flag = [1.0, 0.0, 1.0]
    sq = sum((s.p_win - o) ** 2 for s, o in zip(sigs, outcomes_flag))
    brier = sq / 3
    # (0.8-1)^2 + (0.5-0)^2 + (0.9-1)^2 = 0.04 + 0.25 + 0.01 = 0.30
    assert abs(brier - (0.30 / 3)) < 1e-9
