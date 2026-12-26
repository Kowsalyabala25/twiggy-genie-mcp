"""SQLAlchemy engine, session factory, and Base model setup.

Compatible with both SQLite (local development) and PostgreSQL (production).
"""

from collections.abc import Generator
from urllib.parse import urlparse
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _normalize_db_url(raw_url: str) -> str:
    """Normalize Render/Neon postgres:// URLs for SQLAlchemy 2.0 + psycopg2."""
    if raw_url.startswith("postgres://"):
        return "postgresql+psycopg2://" + raw_url[len("postgres://") :]
    if raw_url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + raw_url[len("postgresql://") :]
    return raw_url


def _build_engine():
    url = _normalize_db_url(settings.database_url)
    connect_args: dict = {}
    engine_kwargs: dict = {
        "pool_pre_ping": True,
        "future": True,
    }

    if url.startswith("sqlite"):
        # Needed when FastAPI handles concurrent requests across threads on SQLite
        connect_args["check_same_thread"] = False
    elif url.startswith("postgresql+psycopg2://"):
        # Neon serverless PostgreSQL requires SSL and scales to zero when idle
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if "sslmode=" not in url.lower() and host not in {"localhost", "127.0.0.1", "::1"}:
            connect_args["sslmode"] = "require"
        engine_kwargs["pool_recycle"] = 300

    engine = create_engine(
        url,
        connect_args=connect_args,
        **engine_kwargs,
    )

    # Enforce SQLite foreign keys just like PostgreSQL does by default
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and guarantee cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
