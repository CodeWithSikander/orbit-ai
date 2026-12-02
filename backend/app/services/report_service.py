"""Read-only aggregate queries for business reporting."""

from datetime import date, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session

from app.models.customer_model import CustomerModel
from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.models.purchase_order_model import PurchaseOrderModel
from app.models.sales_order_item_model import SalesOrderItemModel
from app.models.sales_order_model import SalesOrderModel
from app.models.supplier_model import SupplierModel
from app.services.order_base_service import order_date_filters
from app.services.product_service import product_service

SALES_STATUSES = ("pending", "confirmed", "shipped", "cancelled")
PURCHASE_STATUSES = ("pending", "approved", "received", "cancelled")


def _status_value(status: Any) -> str:
    return str(status)


def _normalize_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class ReportService:
    """Calculates report metrics using SQL aggregates and existing services."""

    def inventory_summary(self, db: Session) -> dict[str, int]:
        inventory_counts = db.execute(
            select(
                func.count(InventoryModel.id),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                InventoryModel.quantity
                                <= InventoryModel.reorder_level,
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case((InventoryModel.quantity == 0, 1), else_=0)
                    ),
                    0,
                ),
            )
        ).one()
        return {
            "total_products": db.execute(
                select(func.count()).select_from(ProductModel)
            ).scalar_one(),
            "active_products": product_service.count_active(db),
            "inventory_records": inventory_counts[0],
            "low_stock_items": inventory_counts[1],
            "out_of_stock_items": inventory_counts[2],
        }

    def sales_summary(
        self,
        db: Session,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[str, Any]:
        filters = order_date_filters(SalesOrderModel, date_from, date_to)
        rows = db.execute(
            select(
                SalesOrderModel.status,
                func.count(),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                SalesOrderModel.status == "shipped",
                                SalesOrderModel.total_amount,
                            ),
                            else_=Decimal("0.00"),
                        )
                    ),
                    Decimal("0.00"),
                ),
            )
            .where(*filters)
            .group_by(SalesOrderModel.status)
        ).all()
        status_counts = {status: 0 for status in SALES_STATUSES}
        completed_sales_value = Decimal("0.00")
        total_orders = 0
        for status, count, value in rows:
            status_key = _status_value(status)
            status_counts[status_key] = count
            total_orders += count
            if status == "shipped":
                completed_sales_value = Decimal(value)
        return {
            "date_from": date_from,
            "date_to": date_to,
            "total_orders": total_orders,
            "status_counts": status_counts,
            "completed_sales_value": completed_sales_value,
        }

    def purchase_summary(
        self,
        db: Session,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[str, Any]:
        filters = order_date_filters(PurchaseOrderModel, date_from, date_to)
        rows = db.execute(
            select(
                PurchaseOrderModel.status,
                func.count(),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                PurchaseOrderModel.status == "received",
                                PurchaseOrderModel.total_amount,
                            ),
                            else_=Decimal("0.00"),
                        )
                    ),
                    Decimal("0.00"),
                ),
            )
            .where(*filters)
            .group_by(PurchaseOrderModel.status)
        ).all()
        status_counts = {status: 0 for status in PURCHASE_STATUSES}
        received_purchase_value = Decimal("0.00")
        total_orders = 0
        for status, count, value in rows:
            status_key = _status_value(status)
            status_counts[status_key] = count
            total_orders += count
            if status == "received":
                received_purchase_value = Decimal(value)
        return {
            "date_from": date_from,
            "date_to": date_to,
            "total_orders": total_orders,
            "status_counts": status_counts,
            "received_purchase_value": received_purchase_value,
        }

    def top_selling_products(
        self,
        db: Session,
        *,
        limit: int,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[dict[str, Any]]:
        filters = (
            SalesOrderModel.status == "shipped",
            *order_date_filters(SalesOrderModel, date_from, date_to),
        )
        rows = db.execute(
            select(
                ProductModel.id,
                ProductModel.name,
                ProductModel.sku,
                func.sum(SalesOrderItemModel.quantity).label("units_sold"),
                func.sum(SalesOrderItemModel.subtotal).label("sales_value"),
            )
            .join(
                SalesOrderItemModel,
                SalesOrderItemModel.product_id == ProductModel.id,
            )
            .join(
                SalesOrderModel,
                SalesOrderModel.id == SalesOrderItemModel.sales_order_id,
            )
            .where(*filters)
            .group_by(ProductModel.id, ProductModel.name, ProductModel.sku)
            .order_by(desc("units_sold"), ProductModel.id)
            .limit(limit)
        ).all()
        return [
            {
                "product_id": product_id,
                "name": name,
                "sku": sku,
                "units_sold": units_sold,
                "sales_value": Decimal(sales_value),
            }
            for product_id, name, sku, units_sold, sales_value in rows
        ]

    def recent_sales_orders(
        self,
        db: Session,
        *,
        limit: int,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[dict[str, Any]]:
        rows = db.execute(
            select(SalesOrderModel, CustomerModel.full_name)
            .join(CustomerModel, SalesOrderModel.customer_id == CustomerModel.id)
            .where(*order_date_filters(SalesOrderModel, date_from, date_to))
            .order_by(SalesOrderModel.order_date.desc(), SalesOrderModel.id.desc())
            .limit(limit)
        ).all()
        return [
            {
                "order_id": order.id,
                "order_number": order.order_number,
                "party_name": party_name,
                "status": order.status,
                "total_amount": order.total_amount,
                "order_date": _normalize_utc(order.order_date),
            }
            for order, party_name in rows
        ]

    def recent_purchase_orders(
        self,
        db: Session,
        *,
        limit: int,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[dict[str, Any]]:
        rows = db.execute(
            select(PurchaseOrderModel, SupplierModel.company_name)
            .join(
                SupplierModel,
                PurchaseOrderModel.supplier_id == SupplierModel.id,
            )
            .where(*order_date_filters(PurchaseOrderModel, date_from, date_to))
            .order_by(
                PurchaseOrderModel.order_date.desc(),
                PurchaseOrderModel.id.desc(),
            )
            .limit(limit)
        ).all()
        return [
            {
                "order_id": order.id,
                "order_number": order.order_number,
                "party_name": party_name,
                "status": order.status,
                "total_amount": order.total_amount,
                "order_date": _normalize_utc(order.order_date),
            }
            for order, party_name in rows
        ]


report_service = ReportService()
