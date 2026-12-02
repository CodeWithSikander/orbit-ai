"""Pydantic schemas for PurchaseOrder CRUD operations."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import (
    NonEmptyStr,
    ORMBaseSchema,
    PositiveId,
    PurchaseOrderStatus,
    UtcDateTime,
)
from app.schemas.purchase_order_item_schema import PurchaseOrderItemResponse


class PurchaseOrderCreate(BaseModel):
    """Payload for creating a new purchase order (total_amount starts at 0.00)."""

    supplier_id: PositiveId
    order_number: NonEmptyStr = Field(..., max_length=50)
    status: PurchaseOrderStatus = "pending"
    order_date: UtcDateTime | None = None


class PurchaseOrderUpdate(BaseModel):
    """Payload for updating an existing purchase order."""

    supplier_id: PositiveId = None
    order_number: NonEmptyStr = Field(default=None, max_length=50)
    status: PurchaseOrderStatus = None
    order_date: UtcDateTime = None


class PurchaseOrderResponse(ORMBaseSchema):
    """Serialized purchase order returned by the API."""

    id: int
    supplier_id: int
    order_number: str
    total_amount: Decimal
    status: str
    order_date: datetime
    created_at: datetime
    updated_at: datetime


class PurchaseOrderDetailResponse(PurchaseOrderResponse):
    """Serialized purchase order including its line items."""

    items: list[PurchaseOrderItemResponse]
