"""Pydantic schemas for Employee CRUD operations."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import (
    EmailStrNorm,
    NonEmptyStr,
    NonNegativeMoney,
    ORMBaseSchema,
    OptionalCleanStr,
)


class EmployeeCreate(BaseModel):
    """Payload for creating a new employee."""

    full_name: NonEmptyStr = Field(..., max_length=150)
    email: EmailStrNorm = Field(..., max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    department: OptionalCleanStr = Field(default=None, max_length=100)
    position: OptionalCleanStr = Field(default=None, max_length=100)
    salary: NonNegativeMoney | None = None
    hire_date: date | None = None
    is_active: bool = True


class EmployeeUpdate(BaseModel):
    """Payload for partially updating an existing employee."""

    full_name: NonEmptyStr = Field(default=None, max_length=150)
    email: EmailStrNorm = Field(default=None, max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    department: OptionalCleanStr = Field(default=None, max_length=100)
    position: OptionalCleanStr = Field(default=None, max_length=100)
    salary: NonNegativeMoney | None = None
    hire_date: date | None = None
    is_active: bool = None


class EmployeeResponse(ORMBaseSchema):
    """Serialized employee returned by the API."""

    id: int
    full_name: str
    email: str
    phone: str | None
    department: str | None
    position: str | None
    salary: NonNegativeMoney | None
    hire_date: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
