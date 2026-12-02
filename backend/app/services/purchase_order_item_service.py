"""Service layer for PurchaseOrderItem CRUD and automatic order total calculation."""

from app.models.purchase_order_item_model import PurchaseOrderItemModel
from app.models.purchase_order_model import PurchaseOrderModel
from app.schemas.purchase_order_item_schema import (
    PurchaseOrderItemCreate,
    PurchaseOrderItemUpdate,
)
from app.services.order_base_service import BaseOrderItemService


class PurchaseOrderItemService(
    BaseOrderItemService[
        PurchaseOrderItemModel, PurchaseOrderItemCreate, PurchaseOrderItemUpdate
    ]
):
    """Business logic and CRUD operations for purchase order line items."""

    model = PurchaseOrderItemModel
    resource_name = "PurchaseOrderItem"
    order_model = PurchaseOrderModel
    order_fk_field = "purchase_order_id"
    order_label = "PurchaseOrder"
    unit_amount_field = "unit_cost"
    allow_product_price_default = False
    mutable_order_statuses = ("pending", "approved")


purchase_order_item_service = PurchaseOrderItemService()
