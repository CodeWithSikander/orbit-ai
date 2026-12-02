"""Pydantic schemas for Customer CRUD operations."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import (
    NonEmptyStr,
    ORMBaseSchema,
    OptionalCleanStr,
    OptionalEmailStrNorm,
)


class CustomerCreate(BaseModel):
    """Payload for creating a new customer."""

    full_name: NonEmptyStr = Field(..., max_length=150)
    email: OptionalEmailStrNorm = Field(default=None, max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    address: OptionalCleanStr = None
    is_active: bool = True


class CustomerUpdate(BaseModel):
    """Payload for partially updating an existing customer."""

    full_name: NonEmptyStr = Field(default=None, max_length=150)
    email: OptionalEmailStrNorm = Field(default=None, max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    address: OptionalCleanStr = None
    is_active: bool = None


class CustomerResponse(ORMBaseSchema):
    """Serialized customer returned by the API."""

    id: int
    full_name: str
    email: str | None
    phone: str | None
    address: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
