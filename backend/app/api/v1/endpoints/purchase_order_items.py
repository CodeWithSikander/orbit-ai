"""API v1 routes for PurchaseOrderItem management."""

from app.api.v1.crud_router import build_crud_router
from app.schemas.purchase_order_item_schema import (
    PurchaseOrderItemCreate,
    PurchaseOrderItemResponse,
    PurchaseOrderItemUpdate,
)
from app.services.purchase_order_item_service import purchase_order_item_service

router = build_crud_router(
    prefix="/purchase-order-items",
    tag="Purchase Order Items",
    service=purchase_order_item_service,
    create_schema=PurchaseOrderItemCreate,
    update_schema=PurchaseOrderItemUpdate,
    response_schema=PurchaseOrderItemResponse,
)
