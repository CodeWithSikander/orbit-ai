"""Pydantic schemas for Inventory CRUD operations."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import (
    NonNegativeQty,
    ORMBaseSchema,
    OptionalCleanStr,
    PositiveId,
    PositiveQty,
)


class InventoryCreate(BaseModel):
    """Payload for creating an inventory record for a product."""

    product_id: PositiveId
    quantity: NonNegativeQty = 0
    reorder_level: NonNegativeQty = 10
    warehouse_location: OptionalCleanStr = Field(default=None, max_length=100)


class InventoryUpdate(BaseModel):
    """Payload for updating inventory stock levels or warehouse location."""

    model_config = ConfigDict(extra="forbid")

    reorder_level: NonNegativeQty = None
    warehouse_location: OptionalCleanStr = Field(default=None, max_length=100)


class InventoryAdjustment(BaseModel):
    """Payload for increasing or decreasing stock through the service layer."""

    model_config = ConfigDict(extra="forbid")

    direction: Literal["increase", "decrease"]
    quantity: PositiveQty


class InventoryResponse(ORMBaseSchema):
    """Serialized inventory record returned by the API."""

    id: int
    product_id: int
    quantity: int
    reorder_level: int
    warehouse_location: str | None
    created_at: datetime
    updated_at: datetime
