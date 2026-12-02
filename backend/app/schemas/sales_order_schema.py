"""Pydantic schemas for SalesOrder CRUD operations."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import (
    NonEmptyStr,
    ORMBaseSchema,
    PositiveId,
    SalesOrderStatus,
    UtcDateTime,
)
from app.schemas.sales_order_item_schema import SalesOrderItemResponse


class SalesOrderCreate(BaseModel):
    """Payload for creating a new sales order (total_amount starts at 0.00)."""

    customer_id: PositiveId
    order_number: NonEmptyStr = Field(..., max_length=50)
    status: SalesOrderStatus = "pending"
    order_date: UtcDateTime | None = None


class SalesOrderUpdate(BaseModel):
    """Payload for updating an existing sales order."""

    customer_id: PositiveId = None
    order_number: NonEmptyStr = Field(default=None, max_length=50)
    status: SalesOrderStatus = None
    order_date: UtcDateTime = None


class SalesOrderResponse(ORMBaseSchema):
    """Serialized sales order returned by the API."""

    id: int
    customer_id: int
    order_number: str
    total_amount: Decimal
    status: str
    order_date: datetime
    created_at: datetime
    updated_at: datetime


class SalesOrderDetailResponse(SalesOrderResponse):
    """Serialized sales order including its line items."""

    items: list[SalesOrderItemResponse]
