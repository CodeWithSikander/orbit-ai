"""SQLAlchemy database engine, session, and declarative base for ORBIT AI."""

from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import DATABASE_URL
from app.db.engine import create_engine_for_url

# `DATABASE_URL` is resolved centrally and shared by Alembic and the application.
engine = create_engine_for_url(DATABASE_URL)

# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


# ---------------------------------------------------------------------------
# Declarative base
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    """Shared declarative base class for all ORBIT AI ORM models."""

    pass
