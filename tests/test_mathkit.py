from __future__ import annotations

import math

import pandas as pd
import pytest

from app.mathkit import indicators, risk, valuation


def test_rsi_known_series():
    # Monotonic series -> RSI is well-defined at the extremes.
    up = list(range(1, 30))
    down = list(range(30, 1, -1))
    assert float(indicators.rsi(up, period=14).iloc[-1]) == 100.0
    assert float(indicators.rsi(down, period=14).iloc[-1]) == 0.0

    # The classic Wilder cut-and-paste series yields a valid in-range value.
    closes = [
        44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42,
        45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00,
        46.03, 46.41, 46.22, 45.64, 46.21, 46.25, 45.71, 46.45,
        45.78, 45.35, 44.03, 44.18, 44.22, 44.57, 43.42, 42.66,
    ]
    last = float(indicators.rsi(closes, period=14).dropna().iloc[-1])
    assert 0.0 <= last <= 100.0


def test_ema_sma_basic():
    s = pd.Series(range(1, 11), dtype="float64")
    assert math.isclose(float(indicators.sma(s, 3).iloc[-1]), 9.0, rel_tol=1e-9)
    assert float(indicators.ema(s, 3).iloc[-1]) > float(indicators.sma(s, 3).iloc[-1])


def test_macd_shape():
    closes = pd.Series([float(i) + (i % 3) for i in range(40)])
    macd_l, sig, hist = indicators.macd(closes)
    assert len(macd_l) == len(sig) == len(hist)
    assert math.isclose(float((macd_l - sig).iloc[-1]), float(hist.iloc[-1]), rel_tol=1e-9)


def test_atr_positive():
    n = 30
    high = pd.Series([10 + i * 0.1 for i in range(n)])
    low = pd.Series([9 + i * 0.1 for i in range(n)])
    close = pd.Series([9.5 + i * 0.1 for i in range(n)])
    a = indicators.atr(high, low, close, period=14)
    assert float(a.dropna().iloc[-1]) > 0


def test_dcf_positive_and_monotonic():
    base = dict(fcf_inr=1000, growth_pct_5y=10, terminal_growth_pct=3, discount_pct=10, shares_outstanding=100)
    fv = valuation.dcf(**base)
    assert fv > 0
    lower = valuation.dcf(growth_pct_5y=5, **{k: v for k, v in base.items() if k != "growth_pct_5y"})
    assert fv > lower


def test_pe_vs_sector():
    assert valuation.pe_vs_sector(15, 20) > 0
    assert valuation.pe_vs_sector(25, 20) < 0


def test_position_size():
    ps = risk.position_size(100000, 1.0, 100, 95)
    assert math.isclose(ps.risk_inr, 1000.0, rel_tol=1e-9)
    assert math.isclose(ps.qty * 100, ps.position_inr, rel_tol=1e-9)


def test_risk_reward():
    assert math.isclose(risk.risk_reward(100, 95, 110), 2.0, rel_tol=1e-9)


def test_atr_stop():
    assert risk.atr_stop(100, 2, 2.0, "BUY") == 96.0
    assert risk.atr_stop(100, 2, 2.0, "SELL") == 104.0


def test_kelly_size_bounded():
    k = risk.kelly_size(100000, 0.6, 2.0, 0.25)
    assert 0 < k <= 100000 * 0.25 + 1
