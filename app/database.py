"""数据库连接与初始化。"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session

from .config import settings

# Sync engine (for Alembic migrations and simple operations)
_is_sqlite = "sqlite" in settings.DATABASE_URL
_connect_args = (
    {"check_same_thread": False}
    if _is_sqlite
    else {"connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "10"))}
)

_engine_kwargs: dict = {
    "connect_args": _connect_args,
    "pool_pre_ping": True,
    "pool_recycle": 3600,
}
if not _is_sqlite:
    _engine_kwargs.update(
        pool_size=int(os.getenv("DB_POOL_SIZE", "20")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "40")),
    )

engine = create_engine(settings.DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Session:
    """Dependency: get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables."""
    # Import all models so they're registered with Base.metadata
    from .models import tenant, user, customer, order, shipment, invoice, document, audit, report, charge_template, exchange_rate, credit_limit  # noqa: F401
    Base.metadata.create_all(bind=engine)
