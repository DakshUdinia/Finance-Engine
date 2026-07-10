from __future__ import annotations

import os
import subprocess

import pytest

from app.config import settings

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BROKER_MODULES = [
    "alpaca",
    "ccxt",
    "ib_insync",
    "robin_stocks",
    "kiteconnect",
    "angelconnect",
    "binance",
    "pybit",
    "oandapy",
    "tda",
    "schwab",
]


def test_live_trading_flag_false():
    assert settings.live_trading is False


def test_no_broker_imports():
    # Walk app source for forbidden broker/execution modules.
    hits = []
    for root, _dirs, files in os.walk(os.path.join(REPO_ROOT, "app")):
        for fn in files:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(root, fn)
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                for i, line in enumerate(fh, 1):
                    low = line.lower()
                    for mod in BROKER_MODULES:
                        if f"import {mod}" in low or f"from {mod}" in low:
                            hits.append(f"{path}:{i}: {line.strip()}")
    assert not hits, f"Broker/execution imports found:\n" + "\n".join(hits)


def test_main_asserts_live_trading():
    main_path = os.path.join(REPO_ROOT, "app", "main.py")
    with open(main_path, "r", encoding="utf-8") as fh:
        content = fh.read()
    assert "assert settings.live_trading is False" in content
