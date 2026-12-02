"""Shared Pydantic base classes, types, and validators for ORBIT AI schemas."""

from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

T = TypeVar("T")

_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def ensure_utc_datetime(value: datetime) -> datetime:
    """Attach UTC timezone if naive, or convert aware datetimes to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def strip_non_empty(value: str) -> str:
    """Strip whitespace and reject empty or whitespace-only strings."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value cannot be empty or whitespace only.")
    return cleaned


def strip_optional(value: str | None) -> str | None:
    """Strip optional strings, returning None when empty."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def validate_email_str(value: str) -> str:
    """Validate and normalize a required email address."""
    cleaned = value.strip().lower()
    if not _EMAIL_REGEX.match(cleaned):
        raise ValueError("Invalid email address format.")
    return cleaned


def validate_optional_email_str(value: str | None) -> str | None:
    """Validate and normalize an optional email address."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return validate_email_str(cleaned)


NonEmptyStr = Annotated[str, AfterValidator(strip_non_empty)]
OptionalCleanStr = Annotated[str | None, AfterValidator(strip_optional)]
EmailStrNorm = Annotated[str, AfterValidator(validate_email_str)]
OptionalEmailStrNorm = Annotated[str | None, AfterValidator(validate_optional_email_str)]

NonNegativeMoney = Annotated[Decimal, Field(ge=Decimal("0.00"), max_digits=12, decimal_places=2)]
PositiveQty = Annotated[int, Field(gt=0)]
NonNegativeQty = Annotated[int, Field(ge=0)]
PositiveId = Annotated[int, Field(gt=0)]
UtcDateTime = Annotated[datetime, AfterValidator(ensure_utc_datetime)]
SalesOrderStatus = Literal["pending", "confirmed", "shipped", "cancelled"]
PurchaseOrderStatus = Literal["pending", "approved", "received", "cancelled"]


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy ORM attribute serialization."""

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated collection wrapper for list endpoints."""

    items: list[T]
    total: int
    skip: int
    limit: int
