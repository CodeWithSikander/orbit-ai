"""Service layer for SalesOrder CRUD operations."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_model import CustomerModel
from app.models.sales_order_item_model import SalesOrderItemModel
from app.models.sales_order_model import SalesOrderModel
from app.schemas.sales_order_schema import SalesOrderCreate, SalesOrderUpdate
from app.services.inventory_service import inventory_service
from app.services.order_base_service import BaseOrderService


class SalesOrderService(
    BaseOrderService[SalesOrderModel, SalesOrderCreate, SalesOrderUpdate]
):
    """Business logic and CRUD operations for sales orders."""

    model = SalesOrderModel
    resource_name = "SalesOrder"
    party_model = CustomerModel
    party_fk_field = "customer_id"
    party_label = "Customer"
    party_search_fields = ("full_name", "email")
    item_model = SalesOrderItemModel
    item_order_fk = "sales_order_id"
    item_label = "sales order item"
    status_transitions = {
        "pending": ("confirmed", "shipped", "cancelled"),
        "confirmed": ("shipped", "cancelled"),
        "shipped": (),
        "cancelled": (),
    }

    def _before_status_update(
        self, db: Session, instance: SalesOrderModel, new_status: str
    ) -> None:
        if new_status != "shipped":
            return

        items = db.execute(
            select(SalesOrderItemModel)
            .where(SalesOrderItemModel.sales_order_id == instance.id)
            .order_by(SalesOrderItemModel.id)
        ).scalars()
        for item in items:
            inventory_service.adjust_stock(
                db,
                item.product_id,
                item.quantity,
                "decrease",
                commit=False,
            )


sales_order_service = SalesOrderService()
