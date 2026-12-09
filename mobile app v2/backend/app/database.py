"""SQLAlchemy 2.0 database engine, session factory, and FastAPI dependency."""

import os
from pathlib import Path
from typing import Generator

# Ensure PostgreSQL libpq.dll is discoverable for pure-Python psycopg fallback when App Control blocks binary .pyd extensions.
_PG_BIN_CANDIDATES = [
    Path(r"C:\Program Files\PostgreSQL\17\bin"),
    Path(r"C:\Program Files\PostgreSQL\18\bin"),
    Path(r"C:\Program Files\PostgreSQL\16\bin"),
]
for _pg_bin in _PG_BIN_CANDIDATES:
    if _pg_bin.is_dir():
        if str(_pg_bin) not in os.environ.get("PATH", ""):
            os.environ["PATH"] = f"{_pg_bin};{os.environ.get('PATH', '')}"
        if hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(str(_pg_bin))
            except OSError:
                pass
        break

try:
    import psycopg  # noqa: F401
except ImportError:
    os.environ.setdefault("PSYCOPG_IMPL", "python")

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and close it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
