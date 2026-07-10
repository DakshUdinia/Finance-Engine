from __future__ import annotations

from typing import Any

import pandas as pd
import yfinance as yf

from app.mathkit import TOOL_REGISTRY
from app.vault import retriever


def get_price(ticker: str) -> dict:
    """Last close + day change from yfinance (appends .NS, maps NIFTY)."""
    sym = ticker.upper()
    if sym == "NIFTY":
        sym = "^NSEI"
    elif not sym.endswith(".NS") and "." not in sym:
        sym = f"{sym}.NS"
    df = yf.download(sym, period="5d", progress=False, auto_adjust=True)
    if isinstance(df.columns, pd.MultiIndex):
        df = df.droplevel(1, axis=1)
    close = float(df["Close"].dropna().iloc[-1])
    prev = float(df["Close"].dropna().iloc[-2])
    return {
        "ticker": ticker.upper(),
        "last_close": close,
        "day_change_pct": round((close - prev) / prev * 100.0, 3),
    }


def search_vault(query: str, folder: str | None = None, ticker: str | None = None, top_k: int | None = None) -> list[dict]:
    chunks = retriever.retrieve(query, top_k=top_k, folders=[folder] if folder else None, ticker=ticker)
    return [
        {
            "path": c.path,
            "folder": c.folder,
            "ticker": c.ticker,
            "text": c.text,
        }
        for c in chunks
    ]


# Non-mathkit tools exposed to the model.
EXTRA_TOOLS = {
    "get_price": get_price,
    "search_vault": search_vault,
}

ALL_TOOLS = {**TOOL_REGISTRY, **EXTRA_TOOLS}


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_price",
            "description": "Get the last close and daily change percent for a ticker via yfinance.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Ticker symbol, e.g. RELIANCE"}
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_vault",
            "description": "Search the user's vault markdown notes for relevant context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "folder": {"type": "string", "description": "Optional folder filter: fa|ta|news|books"},
                    "ticker": {"type": "string", "description": "Optional ticker filter"},
                    "top_k": {"type": "integer", "description": "Number of chunks"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rsi",
            "description": "Relative Strength Index for a ticker (0-100).",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "period": {"type": "integer", "default": 14},
                    "window": {"type": "string", "default": "6mo"},
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "atr",
            "description": "Average True Range (volatility) for a ticker.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "period": {"type": "integer", "default": 14},
                    "window": {"type": "string", "default": "6mo"},
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "macd",
            "description": "MACD line, signal line and histogram for a ticker.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "window": {"type": "string", "default": "6mo"},
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "atr_stop",
            "description": "Compute a stop price using ATR multiples from entry.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entry": {"type": "number"},
                    "atr_value": {"type": "number"},
                    "mult": {"type": "number", "default": 2.0},
                    "side": {"type": "string", "enum": ["BUY", "SELL", "ACCUMULATE", "REDUCE"]},
                },
                "required": ["entry", "atr_value", "side"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "risk_reward",
            "description": "Reward/risk ratio given entry, stop and target.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entry": {"type": "number"},
                    "stop": {"type": "number"},
                    "target": {"type": "number"},
                },
                "required": ["entry", "stop", "target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "kelly_size",
            "description": "Fractional-Kelly position size in INR (capped at fixed-fractional base).",
            "parameters": {
                "type": "object",
                "properties": {
                    "bankroll": {"type": "number"},
                    "p_win": {"type": "number"},
                    "entry": {"type": "number"},
                    "stop": {"type": "number"},
                    "target": {"type": "number"},
                    "fraction": {"type": "number", "default": 0.25},
                },
                "required": ["bankroll", "p_win", "entry", "stop", "target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "position_size",
            "description": "Fixed-fractional position sizing.", "parameters": {
                "type": "object",
                "properties": {
                    "bankroll": {"type": "number"},
                    "risk_pct": {"type": "number"},
                    "entry": {"type": "number"},
                    "stop": {"type": "number"},
                },
                "required": ["bankroll", "risk_pct", "entry", "stop"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "dcf",
            "description": "Discounted cash flow fair value per share (INR).",
            "parameters": {
                "type": "object",
                "properties": {
                    "fcf_inr": {"type": "number"},
                    "growth_pct_5y": {"type": "number"},
                    "terminal_growth_pct": {"type": "number"},
                    "discount_pct": {"type": "number"},
                    "shares_outstanding": {"type": "number"},
                },
                "required": ["fcf_inr", "growth_pct_5y", "terminal_growth_pct", "discount_pct", "shares_outstanding"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pe_vs_sector",
            "description": "Margin of safety (%) vs sector PE.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pe": {"type": "number"},
                    "sector_pe": {"type": "number"},
                },
                "required": ["pe", "sector_pe"],
            },
        },
    },
]


def dispatch(name: str, arguments: dict) -> Any:
    if name not in ALL_TOOLS:
        raise ValueError(f"Unknown tool: {name}")
    return ALL_TOOLS[name](**arguments)
