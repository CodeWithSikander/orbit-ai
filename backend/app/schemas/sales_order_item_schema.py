"""Pydantic schemas for SalesOrderItem CRUD operations."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.common import NonNegativeMoney, ORMBaseSchema, PositiveId, PositiveQty


class SalesOrderItemCreate(BaseModel):
    """Payload for adding a line item to a sales order."""

    sales_order_id: PositiveId
    product_id: PositiveId
    quantity: PositiveQty
    unit_price: NonNegativeMoney | None = None


class SalesOrderItemUpdate(BaseModel):
    """Payload for updating a sales order line item."""

    product_id: PositiveId = None
    quantity: PositiveQty = None
    unit_price: NonNegativeMoney = None


class SalesOrderItemResponse(ORMBaseSchema):
    """Serialized sales order line item returned by the API."""

    id: int
    sales_order_id: int
    product_id: int
    quantity: int
    unit_price: Decimal
    subtotal: Decimal
    created_at: datetime
    updated_at: datetime
