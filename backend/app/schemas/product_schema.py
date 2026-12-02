"""Pydantic schemas for Product CRUD operations."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr, NonNegativeMoney, ORMBaseSchema, OptionalCleanStr


class ProductCreate(BaseModel):
    """Payload for creating a new product."""

    name: NonEmptyStr = Field(..., max_length=150)
    sku: NonEmptyStr = Field(..., max_length=50)
    description: OptionalCleanStr = None
    price: NonNegativeMoney
    is_active: bool = True


class ProductUpdate(BaseModel):
    """Payload for partially updating an existing product."""

    name: NonEmptyStr = Field(default=None, max_length=150)
    sku: NonEmptyStr = Field(default=None, max_length=50)
    description: OptionalCleanStr = None
    price: NonNegativeMoney = None
    is_active: bool = None


class ProductResponse(ORMBaseSchema):
    """Serialized product returned by the API."""

    id: int
    name: str
    sku: str
    description: str | None
    price: NonNegativeMoney
    is_active: bool
    created_at: datetime
    updated_at: datetime
