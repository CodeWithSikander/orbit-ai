"""Service layer for PurchaseOrder CRUD operations."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.purchase_order_item_model import PurchaseOrderItemModel
from app.models.purchase_order_model import PurchaseOrderModel
from app.models.supplier_model import SupplierModel
from app.schemas.purchase_order_schema import PurchaseOrderCreate, PurchaseOrderUpdate
from app.services.inventory_service import inventory_service
from app.services.order_base_service import BaseOrderService


class PurchaseOrderService(
    BaseOrderService[PurchaseOrderModel, PurchaseOrderCreate, PurchaseOrderUpdate]
):
    """Business logic and CRUD operations for purchase orders."""

    model = PurchaseOrderModel
    resource_name = "PurchaseOrder"
    party_model = SupplierModel
    party_fk_field = "supplier_id"
    party_label = "Supplier"
    party_search_fields = ("company_name", "contact_person", "email")
    item_model = PurchaseOrderItemModel
    item_order_fk = "purchase_order_id"
    item_label = "purchase order item"
    status_transitions = {
        "pending": ("approved", "received", "cancelled"),
        "approved": ("received", "cancelled"),
        "received": (),
        "cancelled": (),
    }

    def _before_status_update(
        self, db: Session, instance: PurchaseOrderModel, new_status: str
    ) -> None:
        if new_status != "received":
            return

        items = db.execute(
            select(PurchaseOrderItemModel)
            .where(PurchaseOrderItemModel.purchase_order_id == instance.id)
            .order_by(PurchaseOrderItemModel.id)
        ).scalars()
        for item in items:
            inventory_service.adjust_stock(
                db,
                item.product_id,
                item.quantity,
                "increase",
                commit=False,
            )


purchase_order_service = PurchaseOrderService()
