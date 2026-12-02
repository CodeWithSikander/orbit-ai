"""Pydantic schemas for PurchaseOrderItem CRUD operations."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.common import NonNegativeMoney, ORMBaseSchema, PositiveId, PositiveQty


class PurchaseOrderItemCreate(BaseModel):
    """Payload for adding a line item to a purchase order."""

    purchase_order_id: PositiveId
    product_id: PositiveId
    quantity: PositiveQty
    unit_cost: NonNegativeMoney


class PurchaseOrderItemUpdate(BaseModel):
    """Payload for updating a purchase order line item."""

    product_id: PositiveId = None
    quantity: PositiveQty = None
    unit_cost: NonNegativeMoney = None


class PurchaseOrderItemResponse(ORMBaseSchema):
    """Serialized purchase order line item returned by the API."""

    id: int
    purchase_order_id: int
    product_id: int
    quantity: int
    unit_cost: Decimal
    subtotal: Decimal
    created_at: datetime
    updated_at: datetime
