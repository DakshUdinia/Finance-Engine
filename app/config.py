from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RiskConfig(BaseModel):
    paper_bankroll_inr: float = 100000.0
    max_risk_per_trade_pct: float = 1.0
    kelly_fraction: float = 0.25


class RetrievalConfig(BaseModel):
    quick_top_k: int = 3
    deep_top_k: int = 8
    chunk_chars: int = 1200
    chunk_overlap: int = 150


class SignalConfig(BaseModel):
    min_conviction_to_log: int = 4
    horizon_days_default: int = 10


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # LLM / Zen endpoint
    zen_api_key: str = ""
    zen_base_url: str = "https://api.opencode.zen/v1"
    zen_model: str = "deepseek-v4-flash"
    fmp_api_key: str = ""

    # paths (resolved later from config.yaml too)
    vault_path: Path = Path("~/financial-vault").expanduser()
    db_path: Path = Path("~/vault-analyst/ledger.sqlite3").expanduser()
    chroma_path: Path = Path("~/vault-analyst/chroma").expanduser()

    live_trading: bool = False

    tickers: list[str] = Field(default_factory=list)
    market_hours_ist: dict[str, str] = Field(
        default_factory=lambda: {"open": "09:15", "close": "15:30"}
    )
    news_poll_minutes: int = 30
    signal_scan_minutes: int = 30
    scoring_time_ist: str = "18:30"

    rss_feeds: list[str] = Field(default_factory=list)
    ticker_aliases: dict[str, list[str]] = Field(default_factory=dict)

    risk: RiskConfig = Field(default_factory=RiskConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    signal: SignalConfig = Field(default_factory=SignalConfig)

    bind_host: str = "127.0.0.1"
    bind_port: int = 8600

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Settings":
        """Load base settings from .env, then overlay config.yaml fields."""
        settings = cls()
        p = Path(path)
        if not p.exists():
            return settings
        with p.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        for key, value in data.items():
            if hasattr(settings, key):
                if key in ("vault_path", "db_path", "chroma_path"):
                    value = Path(value).expanduser()
                elif key in ("risk", "retrieval", "signal"):
                    sub = getattr(settings, key)
                    for sk, sv in (value or {}).items():
                        setattr(sub, sk, sv)
                    continue
                setattr(settings, key, value)
        return settings

    def resolved_tickers(self) -> list[str]:
        return [t.upper() for t in self.tickers]


def load_settings(config_path: str | Path | None = None) -> Settings:
    if config_path is None:
        candidate = Path("config.yaml")
        if not candidate.exists():
            candidate = Path(__file__).resolve().parent.parent / "config.yaml"
        config_path = candidate if candidate.exists() else None
    if config_path is None:
        return Settings()
    return Settings.from_yaml(config_path)


# Module-level singleton used across the app.
settings: Settings = load_settings()
