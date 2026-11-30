import logging
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_engine(settings: Settings | None = None) -> Engine:
    """Create and cache the SQLAlchemy synchronous engine.

    Configures connection pooling with pre-ping validation to avoid stale connections.
    """
    if settings is None:
        settings = get_settings()

    db_url = settings.database_url

    # Check for in-memory SQLite (primarily used in testing environments)
    if db_url.startswith("sqlite"):
        engine = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=settings.db_echo,
        )
    else:
        engine = create_engine(
            db_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout,
            pool_recycle=settings.db_pool_recycle,
            pool_pre_ping=settings.db_pool_pre_ping,
            echo=settings.db_echo,
        )

    logger.debug("SQLAlchemy database engine initialized")
    return engine


@lru_cache
def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Provide a thread-safe Session factory bound to the database engine."""
    if engine is None:
        engine = get_engine()

    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a managed database session per request.

    Guarantees session teardown and rollback upon unexpected failures.
    Transaction commits are managed explicitly by repositories/services.
    """
    session_factory = get_session_factory()
    session = session_factory()
    try:
        yield session
    except Exception as exc:
        logger.error("Unhandled exception during database transaction: %s", exc)
        session.rollback()
        raise
    finally:
        session.close()
