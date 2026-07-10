from __future__ import annotations

from typing import Tuple

import pandas as pd
import yfinance as yf

NIFTY_YFINANCE = "^NSEI"


def _to_series(values) -> pd.Series:
    if isinstance(values, pd.Series):
        return values.reset_index(drop=True)
    return pd.Series(values, dtype="float64").reset_index(drop=True)


def sma(closes, window: int = 20) -> pd.Series:
    s = _to_series(closes)
    return s.rolling(window).mean()


def ema(closes, span: int = 20) -> pd.Series:
    s = _to_series(closes)
    return s.ewm(span=span, adjust=False).mean()


def rsi(closes, period: int = 14) -> pd.Series:
    s = _to_series(closes)
    delta = s.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    out = 100 - (100 / (1 + rs))
    out = out.where(avg_loss != 0, 100.0)
    out = out.where(avg_gain != 0, 0.0)
    return out


def macd(closes, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    s = _to_series(closes)
    ema_fast = s.ewm(span=fast, adjust=False).mean()
    ema_slow = s.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def atr(high, low, close, period: int = 14) -> pd.Series:
    high = _to_series(high)
    low = _to_series(low)
    close = _to_series(close)
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def fetch_ohlcv(ticker: str, period: str = "6mo") -> pd.DataFrame:
    """Fetch OHLCV via yfinance. Appends .NS for NSE tickers, maps NIFTY -> ^NSEI."""
    sym = ticker.upper()
    if sym == "NIFTY":
        sym = NIFTY_YFINANCE
    elif not sym.endswith(".NS") and "." not in sym:
        sym = f"{sym}.NS"
    df = yf.download(sym, period=period, progress=False, auto_adjust=True)
    if isinstance(df.columns, pd.MultiIndex):
        df = df.droplevel(1, axis=1)
    df = df.reset_index()
    return df
