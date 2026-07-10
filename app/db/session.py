from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.models import Base

_engine = None
_SessionLocal = None


def _resolve_db_url() -> str:
    path: Path = settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path}"


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            _resolve_db_url(),
            connect_args={"check_same_thread": False},
            future=True,
        )
    return _engine


def get_session_factory() -> sessionmaker:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            future=True,
            # Rows are returned to callers after the session closes (e.g.
            # writer.write_ledger_and_note); keep attributes readable instead
            # of raising DetachedInstanceError.
            expire_on_commit=False,
        )
    return _SessionLocal


def init_db() -> None:
    """Create all tables directly (used by bootstrap; Alembic also manages)."""
    Base.metadata.create_all(get_engine())


def get_session():
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()
