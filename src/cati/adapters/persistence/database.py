"""SQLAlchemy database engine, session factory, and declarative base.

Stage 4 — Persistence. Provides the connection to PostgreSQL (configured
via settings.DATABASE_URL) and a session context manager used by the
PostgreSQL repository adapters.

All writes happen inside an explicit transaction block. If any operation
fails, the transaction is rolled back so no partial state is persisted.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from cati.config import settings


class Base(DeclarativeBase):
    """Declarative base for all CATI SQLAlchemy models."""


_engine = None
_SessionLocal = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            future=True,
        )
    return _engine


def configure_engine(url: str) -> None:
    """Recreate the engine and session factory (used by tests).

    Allows tests to point at an in-memory SQLite database instead of the
    configured PostgreSQL URL while keeping production behavior unchanged.
    """
    global _engine, _SessionLocal
    _engine = create_engine(url, pool_pre_ping=True, future=True)
    _SessionLocal = sessionmaker(
        bind=_engine,
        autoflush=False,
        autocommit=False,
        future=True,
    )


def get_engine():
    """Return the current SQLAlchemy engine (used by tests)."""
    return _get_engine()


def _get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=_get_engine(),
            autoflush=False,
            autocommit=False,
            future=True,
        )
    return _SessionLocal


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transactional scope around a series of operations.

    Commits on success, rolls back on any exception, and always closes the
    session.
    """
    session = _get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def dispose_engine() -> None:
    """Dispose of the engine connection pool (mainly for tests)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
    _SessionLocal = None
