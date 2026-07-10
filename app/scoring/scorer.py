from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import yfinance as yf

from app.config import settings
from app.db import session as dbsession
from app.db.models import DailyScore, Outcome, Signal as SignalRow

logger = logging.getLogger("scoring.scorer")


def _sym_for(ticker: str) -> str:
    t = ticker.upper()
    if t == "NIFTY":
        return "^NSEI"
    if not t.endswith(".NS") and "." not in t:
        return f"{t}.NS"
    return t


def fetch_since(ticker: str, since: datetime) -> pd.DataFrame:
    sym = _sym_for(ticker)
    start = (since - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    df = yf.download(sym, start=start, progress=False, auto_adjust=True)
    if isinstance(df.columns, pd.MultiIndex):
        df = df.droplevel(1, axis=1)
    df = df.reset_index()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    return df


def resolve_signal(sig: SignalRow, df: pd.DataFrame) -> dict | None:
    """Return outcome dict if the signal resolves, else None (still open)."""
    side = sig.action in ("BUY", "ACCUMULATE")
    created = sig.created_at.date()
    rows = df[df["Date"] >= created].reset_index(drop=True)
    if rows.empty:
        return None

    for i, row in rows.iterrows():
        low = float(row["Low"])
        high = float(row["High"])
        close = float(row["Close"])
        days_held = (row["Date"] - created).days

        if side:
            if low <= sig.stop_price:
                return _outcome(sig, "HIT_STOP", sig.stop_price, days_held)
            if high >= sig.target_price:
                return _outcome(sig, "HIT_TARGET", sig.target_price, days_held)
        else:
            if high >= sig.stop_price:
                return _outcome(sig, "HIT_STOP", sig.stop_price, days_held)
            if low <= sig.target_price:
                return _outcome(sig, "HIT_TARGET", sig.target_price, days_held)

        if days_held > sig.horizon_days:
            return _outcome(sig, "EXPIRED", close, days_held)
    return None


def _outcome(sig: SignalRow, resolution: str, exit_price: float, days_held: int) -> dict:
    if sig.action in ("BUY", "ACCUMULATE"):
        pnl_pct = (exit_price - sig.entry_price) / sig.entry_price * 100.0
    else:
        pnl_pct = (sig.entry_price - exit_price) / sig.entry_price * 100.0
    pnl_inr = pnl_pct / 100.0 * sig.position_size_inr
    return {
        "resolution": resolution,
        "exit_price": exit_price,
        "pnl_pct": round(pnl_pct, 3),
        "pnl_inr": round(pnl_inr, 2),
        "days_held": days_held,
    }


def score_open_signals() -> int:
    session = dbsession.get_session_factory()()
    resolved = 0
    try:
        open_signals = session.query(SignalRow).filter(SignalRow.status == "OPEN").all()
        for sig in open_signals:
            if sig.action == "NO_SIGNAL":
                continue
            df = fetch_since(sig.ticker, sig.created_at)
            out = resolve_signal(sig, df)
            if out is None:
                continue
            oc = Outcome(
                signal_id=sig.id,
                resolution=out["resolution"],
                exit_price=out["exit_price"],
                pnl_pct=out["pnl_pct"],
                pnl_inr=out["pnl_inr"],
                days_held=out["days_held"],
            )
            session.add(oc)
            sig.status = out["resolution"]
            resolved += 1
        session.commit()
    finally:
        session.close()
    return resolved


def recompute_daily_scores() -> DailyScore:
    session = dbsession.get_session_factory()()
    try:
        signals = session.query(SignalRow).all()
        outcomes = session.query(Outcome).all()
        n_open = sum(1 for s in signals if s.status == "OPEN")
        n_resolved = len(outcomes)
        hit_rate = 0.0
        avg_pnl = 0.0
        total_pnl = 0.0
        ev = 0.0
        brier = None
        if outcomes:
            wins = sum(1 for o in outcomes if o.resolution == "HIT_TARGET")
            hit_rate = wins / n_resolved
            avg_pnl = sum(o.pnl_pct for o in outcomes) / n_resolved
            total_pnl = sum(o.pnl_inr for o in outcomes)
            ev = total_pnl / n_resolved
            # Brier score over resolved signals: (p_win - outcome)^2 where
            # outcome is 1 if the trade was profitable (HIT_TARGET) else 0.
            sq = 0.0
            for o in outcomes:
                sig = o.signal
                outcome = 1.0 if o.resolution == "HIT_TARGET" else 0.0
                sq += (sig.p_win - outcome) ** 2
            brier = sq / n_resolved

        today = date.today()
        row = session.get(DailyScore, today)
        if row is None:
            row = DailyScore(date=today)
            session.add(row)
        row.n_open = n_open
        row.n_resolved = n_resolved
        row.hit_rate = round(hit_rate, 4)
        row.avg_pnl_pct = round(avg_pnl, 4)
        row.total_pnl_inr = round(total_pnl, 2)
        row.ev_per_signal_inr = round(ev, 2)
        row.brier = round(brier, 4) if brier is not None else None
        session.commit()
        session.refresh(row)
        return row
    finally:
        session.close()


def render_scorecard(row: DailyScore) -> Path:
    vault = Path(settings.vault_path)
    reports = vault / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    path = reports / f"{date.today():%Y-%m-%d}-scorecard.md"
    md = (
        f"# Scorecard {date.today()}\n\n"
        f"- Open signals: {row.n_open}\n"
        f"- Resolved: {row.n_resolved}\n"
        f"- Hit rate: {row.hit_rate:.2%}\n"
        f"- Avg P&L %: {row.avg_pnl_pct:.2f}\n"
        f"- Cumulative paper P&L: ₹{row.total_pnl_inr:,.0f}\n"
        f"- EV per signal: ₹{row.ev_per_signal_inr:,.0f}\n"
        f"- Brier: {row.brier}\n"
    )
    path.write_text(md, encoding="utf-8")
    return path


def run_scoring() -> dict:
    resolved = score_open_signals()
    row = recompute_daily_scores()
    path = render_scorecard(row)
    return {"resolved": resolved, "scorecard": str(path), "daily": row}
