from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.db import session as dbsession
from app.db.models import DailyScore, Signal as SignalRow

router = APIRouter()


class SignalOut(BaseModel):
    id: int
    ticker: str
    action: str
    conviction: int
    p_win: float
    entry_price: float
    stop_price: float
    target_price: float
    horizon_days: int
    position_size_inr: float
    status: str
    created_at: str
    news_file: str | None
    md_path: str | None


@router.get("/signals", response_model=list[SignalOut])
def get_signals(status: str | None = None):
    session = dbsession.get_session_factory()()
    try:
        q = session.query(SignalRow)
        if status:
            q = q.filter(SignalRow.status == status)
        rows = q.order_by(SignalRow.created_at.desc()).all()
        return [
            SignalOut(
                id=r.id,
                ticker=r.ticker,
                action=r.action,
                conviction=r.conviction,
                p_win=r.p_win,
                entry_price=r.entry_price,
                stop_price=r.stop_price,
                target_price=r.target_price,
                horizon_days=r.horizon_days,
                position_size_inr=r.position_size_inr,
                status=r.status,
                created_at=r.created_at.isoformat(),
                news_file=r.news_file,
                md_path=r.md_path,
            )
            for r in rows
        ]
    finally:
        session.close()


@router.get("/report")
def get_report():
    session = dbsession.get_session_factory()()
    try:
        row = session.get(DailyScore, date.today())
        if row is None:
            return PlainTextResponse("No scorecard for today yet.")
        return PlainTextResponse(
            f"# Scorecard {row.date}\n\n"
            f"- Open: {row.n_open}\n- Resolved: {row.n_resolved}\n"
            f"- Hit rate: {row.hit_rate}\n- Brier: {row.brier}\n"
            f"- EV/signal: {row.ev_per_signal_inr}\n- Total P&L: {row.total_pnl_inr}\n"
        )
    finally:
        session.close()
