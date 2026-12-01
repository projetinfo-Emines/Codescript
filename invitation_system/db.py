"""
Database connection and session lifecycle management using SQLAlchemy 2.0.
Provides robust connection pooling and context-managed sessions.
"""

import logging
from contextlib import contextmanager
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session as SASession, sessionmaker
from invitation_system.config import settings

logger = logging.getLogger(__name__)


def create_db_engine(db_uri: str | None = None):
    """
    Creates and configures a SQLAlchemy engine with connection pooling and health checks.
    """
    uri = db_uri or settings.sqlalchemy_database_uri
    logger.debug(f"Configuring database engine for URI: {uri.split('@')[-1] if '@' in uri else uri}")

    engine_kwargs = {
        "pool_pre_ping": True,  # Verifies connections before dispensing from pool
        "echo": settings.LOG_LEVEL.upper() == "DEBUG",
    }

    # Only apply connection pool sizing for actual network connections (e.g., PostgreSQL)
    if not uri.startswith("sqlite"):
        engine_kwargs.update({
            "pool_size": 5,
            "max_overflow": 10,
            "pool_timeout": 30,
            "pool_recycle": 1800,
        })

    return create_engine(uri, **engine_kwargs)


# Initialize shared application engine
engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@contextmanager
def get_db_session() -> Generator[SASession, None, None]:
    """
    Context manager yielding a transactional database session.
    Automatically commits on normal exit and rolls back on exception.
    """
    session: SASession = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.error(f"Database session rolled back due to error: {exc}")
        raise
    finally:
        session.close()


def check_db_connection() -> bool:
    """Verify database connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connectivity check succeeded.")
        return True
    except Exception as exc:
        logger.error(f"Database connectivity check failed: {exc}")
        return False
