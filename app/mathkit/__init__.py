from __future__ import annotations

from app.mathkit import indicators, risk, valuation


def _rsi(ticker: str, period: int = 14, window: str = "6mo") -> float:
    df = indicators.fetch_ohlcv(ticker, period=window)
    series = indicators.rsi(df["Close"], period=period)
    return float(series.dropna().iloc[-1])


def _atr(ticker: str, period: int = 14, window: str = "6mo") -> float:
    df = indicators.fetch_ohlcv(ticker, period=window)
    series = indicators.atr(df["High"], df["Low"], df["Close"], period=period)
    return float(series.dropna().iloc[-1])


def _macd(ticker: str, window: str = "6mo") -> dict:
    df = indicators.fetch_ohlcv(ticker, period=window)
    macd_l, signal_l, hist = indicators.macd(df["Close"])
    return {
        "macd": float(macd_l.dropna().iloc[-1]),
        "signal": float(signal_l.dropna().iloc[-1]),
        "hist": float(hist.dropna().iloc[-1]),
    }


def _dcf(
    fcf_inr: float,
    growth_pct_5y: float,
    terminal_growth_pct: float,
    discount_pct: float,
    shares_outstanding: float,
) -> float:
    return valuation.dcf(fcf_inr, growth_pct_5y, terminal_growth_pct, discount_pct, shares_outstanding)


def _pe_vs_sector(pe: float, sector_pe: float) -> float:
    return valuation.pe_vs_sector(pe, sector_pe)


def _position_size(bankroll: float, risk_pct: float, entry: float, stop: float) -> dict:
    ps = risk.position_size(bankroll, risk_pct, entry, stop)
    return {"qty": ps.qty, "position_inr": ps.position_inr, "risk_inr": ps.risk_inr}


def _risk_reward(entry: float, stop: float, target: float) -> float:
    return risk.risk_reward(entry, stop, target)


def _atr_stop(entry: float, atr_value: float, mult: float = 2.0, side: str = "BUY") -> float:
    return risk.atr_stop(entry, atr_value, mult, side)


def _kelly_size(
    bankroll: float, p_win: float, entry: float, stop: float, target: float, fraction: float = 0.25
) -> float:
    rr = risk.risk_reward(entry, stop, target)
    full = risk.kelly_size(bankroll, p_win, rr, fraction)
    base = risk.position_size(bankroll, 1.0, entry, stop).position_inr
    return min(full, base)


TOOL_REGISTRY = {
    "rsi": _rsi,
    "atr": _atr,
    "macd": _macd,
    "dcf": _dcf,
    "pe_vs_sector": _pe_vs_sector,
    "position_size": _position_size,
    "risk_reward": _risk_reward,
    "atr_stop": _atr_stop,
    "kelly_size": _kelly_size,
}

__all__ = ["TOOL_REGISTRY"]
