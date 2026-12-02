"""Pydantic schemas for Supplier CRUD operations."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import (
    NonEmptyStr,
    ORMBaseSchema,
    OptionalCleanStr,
    OptionalEmailStrNorm,
)


class SupplierCreate(BaseModel):
    """Payload for creating a new supplier."""

    company_name: NonEmptyStr = Field(..., max_length=150)
    contact_person: OptionalCleanStr = Field(default=None, max_length=150)
    email: OptionalEmailStrNorm = Field(default=None, max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    address: OptionalCleanStr = None
    is_active: bool = True


class SupplierUpdate(BaseModel):
    """Payload for partially updating an existing supplier."""

    company_name: NonEmptyStr = Field(default=None, max_length=150)
    contact_person: OptionalCleanStr = Field(default=None, max_length=150)
    email: OptionalEmailStrNorm = Field(default=None, max_length=255)
    phone: OptionalCleanStr = Field(default=None, max_length=30)
    address: OptionalCleanStr = None
    is_active: bool = None


class SupplierResponse(ORMBaseSchema):
    """Serialized supplier returned by the API."""

    id: int
    company_name: str
    contact_person: str | None
    email: str | None
    phone: str | None
    address: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
