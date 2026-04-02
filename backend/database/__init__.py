"""
Database initialization and session management.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import os

from config import settings
from .models import Base


# ──── Database Setup ────
# For development, we use SQLite. In production, use Supabase PostgreSQL.

if settings.DEBUG and not settings.SUPABASE_DB_URL:
    # Development: In-memory SQLite
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    # Production: Supabase PostgreSQL
    engine = create_engine(
        settings.SUPABASE_DB_URL,
        echo=settings.DEBUG,
        pool_pre_ping=True,  # Test connection before using
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Session:
    """
    Dependency for FastAPI to inject database session.
    Usage in route: def get_users(db: Session = Depends(get_db))
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Create all tables in the database.
    Call this once at app startup.
    """
    Base.metadata.create_all(bind=engine)


async def async_init_db():
    """
    Async version of init_db (for async context).
    """
    # Note: For async, we'd use async SQLAlchemy, but for MVP we'll use sync
    init_db()
