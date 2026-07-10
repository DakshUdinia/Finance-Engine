from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_query, routes_signals
from app.config import settings
from app.db import session as dbsession
from app.db.models import Base
from app.news import fetcher as news_fetcher
from app.scoring import scorer
from app.signals import engine as signal_engine
from app.vault import watcher as vault_watcher

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("finance-engine")

assert settings.live_trading is False, "Live trading is permanently disabled in this build."

_scheduler = None


def _within_market_window() -> bool:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    # Market hours are defined in IST; evaluate against IST regardless of the
    # host's local timezone (the scheduler itself runs in Asia/Kolkata).
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    if now.weekday() >= 5:
        return False
    open_h, open_m = settings.market_hours_ist["open"].split(":")
    close_h, close_m = settings.market_hours_ist["close"].split(":")
    cur = now.hour * 60 + now.minute
    lo = int(open_h) * 60 + int(open_m) - 60
    hi = int(close_h) * 60 + int(close_m) + 60
    return lo <= cur <= hi


def _safe(job_name: str, fn):
    def _wrapped():
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            logger.exception("job %s failed: %s", job_name, exc)

    return _wrapped


def _start_scheduler():
    global _scheduler
    from apscheduler.schedulers.background import BackgroundScheduler

    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")

    def _news_job():
        if _within_market_window():
            news_fetcher.fetch_news()

    # Drain the watcher's debounced queue so created/modified md files actually
    # get (re)indexed. The handler only records pending paths; without this job
    # nothing ever calls flush() and the vault is never indexed incrementally.
    _scheduler.add_job(_safe("vault_flush", vault_watcher.flush), "interval", seconds=2)

    _scheduler.add_job(_safe("news", _news_job), "interval", minutes=settings.news_poll_minutes)
    _scheduler.add_job(_safe("signals", signal_engine.scan_signals), "interval", minutes=settings.signal_scan_minutes)
    _scheduler.add_job(
        _safe("scoring", scorer.run_scoring),
        "cron",
        hour=int(settings.scoring_time_ist.split(":")[0]),
        minute=int(settings.scoring_time_ist.split(":")[1]),
        day_of_week="mon-fri",
    )
    _scheduler.start()


@asynccontextmanager
async def lifespan(app: FastAPI):
    dbsession.init_db()
    vault_watcher.start_watcher()
    _start_scheduler()
    logger.info("Finance-Engine started. live_trading=%s", settings.live_trading)
    yield
    if _scheduler:
        _scheduler.shutdown(wait=False)
    vault_watcher.stop_watcher()


app = FastAPI(title="Finance-Engine", lifespan=lifespan)

app.include_router(routes_query.router)
app.include_router(routes_signals.router)

STATIC_DIR = str(__import__("pathlib").Path(__file__).resolve().parent / "api" / "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health():
    try:
        from app.vault import indexer

        chunks = indexer.get_collection().count()
    except Exception:
        chunks = -1
    return {
        "status": "ok",
        "live_trading": settings.live_trading,
        "scheduler_running": bool(_scheduler and _scheduler.running),
        "chroma_chunks": chunks,
    }


@app.get("/")
def index():
    return FileResponse(f"{STATIC_DIR}/index.html")
