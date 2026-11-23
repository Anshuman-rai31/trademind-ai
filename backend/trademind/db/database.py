"""SQLite connection management using SQLAlchemy 2.0."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from trademind.config import settings

_engine: Engine | None = None
_SessionFactory: sessionmaker[Session] | None = None
_db_url_override: str | None = None


def configure_db(url: str) -> None:
    """Override the DB URL and reset cached engine/session (used by tests)."""
    global _engine, _SessionFactory, _db_url_override
    _db_url_override = url
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionFactory = None


def get_engine() -> Engine:
    """Return a lazily-initialised SQLAlchemy engine (SQLite)."""
    global _engine
    if _engine is None:
        url = _db_url_override or settings.db_url
        if _db_url_override is None:
            settings.ensure_dirs()
        _engine = create_engine(
            url,
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    """Return a session factory bound to the current engine."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _SessionFactory


def init_db() -> None:
    """Create all tables based on the ORM schema."""
    # Import here to avoid circular import at module load time.
    from trademind.db.schema import Base  # noqa: F401

    Base.metadata.create_all(get_engine())


def SessionLocal() -> sessionmaker[Session]:
    """Backwards-compatible alias for ``get_sessionmaker``."""
    return get_sessionmaker()


@contextmanager
def db_session() -> Iterator[Session]:
    """Context manager yielding a session that is closed on exit."""
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yields a DB session per request."""
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()
