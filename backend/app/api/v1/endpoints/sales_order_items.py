"""API v1 routes for SalesOrderItem management."""

from app.api.v1.crud_router import build_crud_router
from app.schemas.sales_order_item_schema import (
    SalesOrderItemCreate,
    SalesOrderItemResponse,
    SalesOrderItemUpdate,
)
from app.services.sales_order_item_service import sales_order_item_service

router = build_crud_router(
    prefix="/sales-order-items",
    tag="Sales Order Items",
    service=sales_order_item_service,
    create_schema=SalesOrderItemCreate,
    update_schema=SalesOrderItemUpdate,
    response_schema=SalesOrderItemResponse,
)
