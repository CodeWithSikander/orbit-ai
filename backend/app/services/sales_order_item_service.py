"""Service layer for SalesOrderItem CRUD and automatic order total calculation."""

from app.models.sales_order_item_model import SalesOrderItemModel
from app.models.sales_order_model import SalesOrderModel
from app.schemas.sales_order_item_schema import (
    SalesOrderItemCreate,
    SalesOrderItemUpdate,
)
from app.services.order_base_service import BaseOrderItemService


class SalesOrderItemService(
    BaseOrderItemService[SalesOrderItemModel, SalesOrderItemCreate, SalesOrderItemUpdate]
):
    """Business logic and CRUD operations for sales order line items."""

    model = SalesOrderItemModel
    resource_name = "SalesOrderItem"
    order_model = SalesOrderModel
    order_fk_field = "sales_order_id"
    order_label = "SalesOrder"
    unit_amount_field = "unit_price"
    allow_product_price_default = True
    mutable_order_statuses = ("pending", "confirmed")


sales_order_item_service = SalesOrderItemService()
