"""Shared base mixin providing audit timestamp columns for all ORBIT AI ORM models."""

from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base  # noqa: F401 — re-exported for model convenience


def _utcnow() -> datetime:
    """Return the current UTC time as a timezone-aware datetime."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """
    Abstract mixin that adds audit timestamp columns to any ORM model.

    OOP Concept - Composition / Mixin:
    Models inherit from both `Base` and `TimestampMixin` to gain these columns
    without duplicating the column definitions across every model class.

    Columns:
        created_at: Set once at INSERT time to the current UTC datetime.
                    Never updated afterwards.
        updated_at: Set at INSERT time and automatically refreshed to the
                    current UTC datetime on every subsequent UPDATE.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,          # Populated by SQLAlchemy on INSERT
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,          # Populated by SQLAlchemy on INSERT
        onupdate=_utcnow,         # Automatically refreshed by SQLAlchemy on UPDATE
        nullable=False,
    )
