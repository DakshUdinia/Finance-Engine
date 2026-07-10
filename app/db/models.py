from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.types import JSON

Base = declarative_base()


def _istnow() -> datetime:
    return datetime.now()


SignalAction = Enum(
    "BUY",
    "SELL",
    "ACCUMULATE",
    "REDUCE",
    "NO_SIGNAL",
    name="signal_action",
)

SignalStatus = Enum(
    "OPEN",
    "HIT_TARGET",
    "HIT_STOP",
    "EXPIRED",
    "INVALID",
    name="signal_status",
)

Resolution = Enum(
    "HIT_TARGET",
    "HIT_STOP",
    "EXPIRED",
    name="resolution",
)


class Signal(Base):
    __tablename__ = "signals"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=_istnow, nullable=False)
    ticker = Column(String, nullable=False, index=True)
    action = Column(SignalAction, nullable=False)
    conviction = Column(Integer, nullable=False)
    p_win = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=False)
    horizon_days = Column(Integer, nullable=False)
    position_size_inr = Column(Float, nullable=False)
    reasoning = Column(Text, nullable=False, default="")
    data_sources = Column(JSON, nullable=False, default=list)
    news_file = Column(String, nullable=True)
    md_path = Column(String, nullable=True)
    status = Column(SignalStatus, nullable=False, default="OPEN")

    outcomes = relationship("Outcome", back_populates="signal", cascade="all, delete-orphan")


class Outcome(Base):
    __tablename__ = "outcomes"

    id = Column(Integer, primary_key=True)
    signal_id = Column(Integer, ForeignKey("signals.id"), nullable=False, index=True)
    resolved_at = Column(DateTime, default=_istnow, nullable=False)
    resolution = Column(Resolution, nullable=False)
    exit_price = Column(Float, nullable=False)
    pnl_pct = Column(Float, nullable=False)
    pnl_inr = Column(Float, nullable=False)
    days_held = Column(Integer, nullable=False)

    signal = relationship("Signal", back_populates="outcomes")


class DailyScore(Base):
    __tablename__ = "daily_scores"

    date = Column(Date, primary_key=True)
    n_open = Column(Integer, nullable=False, default=0)
    n_resolved = Column(Integer, nullable=False, default=0)
    hit_rate = Column(Float, nullable=False, default=0.0)
    avg_pnl_pct = Column(Float, nullable=False, default=0.0)
    total_pnl_inr = Column(Float, nullable=False, default=0.0)
    brier = Column(Float, nullable=True)
    ev_per_signal_inr = Column(Float, nullable=False, default=0.0)


class QueryLog(Base):
    __tablename__ = "query_log"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=_istnow, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False, default="")
    route = Column(String, nullable=True)
    tool_calls = Column(JSON, nullable=False, default=list)
    latency_ms = Column(Integer, nullable=False, default=0)
    tokens_in = Column(Integer, nullable=False, default=0)
    tokens_out = Column(Integer, nullable=False, default=0)


class FetchedURL(Base):
    __tablename__ = "fetched_urls"
    __table_args__ = (UniqueConstraint("url_hash", name="uq_url_hash"),)

    url_hash = Column(String, primary_key=True)
    url = Column(String, nullable=False)
    fetched_at = Column(DateTime, default=_istnow, nullable=False)
