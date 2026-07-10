from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PositionSize:
    qty: float
    position_inr: float
    risk_inr: float


def position_size(bankroll: float, risk_pct: float, entry: float, stop: float) -> PositionSize:
    """Fixed-fractional position sizing from risk budget."""
    if entry == stop:
        raise ValueError("entry and stop cannot be equal")
    risk_per_share = abs(entry - stop)
    risk_inr = bankroll * (risk_pct / 100.0)
    qty = risk_inr / risk_per_share
    position_inr = qty * entry
    return PositionSize(qty=qty, position_inr=position_inr, risk_inr=risk_inr)


def risk_reward(entry: float, stop: float, target: float) -> float:
    """Reward/risk ratio. Positive for a valid long setup."""
    risk = abs(entry - stop)
    reward = abs(target - entry)
    if risk == 0:
        raise ValueError("entry and stop cannot be equal")
    return reward / risk


def atr_stop(entry: float, atr_value: float, mult: float = 2.0, side: str = "BUY") -> float:
    side = side.upper()
    if side in ("BUY", "ACCUMULATE"):
        return round(entry - mult * atr_value, 2)
    return round(entry + mult * atr_value, 2)


def kelly_size(bankroll: float, p_win: float, rr_ratio: float, fraction: float = 0.25) -> float:
    """Fractional-Kelly position sizing capped at fraction of bankroll by edge.

    p_win: probability of win, rr_ratio: reward/risk. Returns position_inr.
    """
    if not (0 < p_win < 1):
        raise ValueError("p_win must be in (0, 1)")
    if rr_ratio <= 0:
        raise ValueError("rr_ratio must be positive")
    kelly = p_win - (1 - p_win) / rr_ratio
    f = max(0.0, kelly) * fraction
    return bankroll * f
