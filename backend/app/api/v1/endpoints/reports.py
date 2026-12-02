"""Authenticated read-only business reports and streaming CSV exports."""

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PurchaseOrderStatus, SalesOrderStatus
from app.schemas.report_schema import (
    InventorySummaryResponse,
    PurchaseSummaryResponse,
    RecentOrderResponse,
    SalesSummaryResponse,
    TopSellingProductResponse,
)
from app.services.csv_export_service import stream_csv_response
from app.services.customer_service import customer_service
from app.services.inventory_service import inventory_service
from app.services.product_service import product_service
from app.services.purchase_order_service import purchase_order_service
from app.services.report_service import report_service
from app.services.sales_order_service import sales_order_service
from app.services.supplier_service import supplier_service

router = APIRouter(tags=["Reports"])
READ_ONLY = [Depends(require_roles(*ALL_ROLES))]


def _validate_date_range(date_from: date | None, date_to: date | None) -> None:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="date_from must not be after date_to.",
        )


@router.get(
    "/reports/inventory-summary",
    response_model=InventorySummaryResponse,
    dependencies=READ_ONLY,
)
def inventory_summary(db: Session = Depends(get_db)) -> dict[str, int]:
    return report_service.inventory_summary(db)


@router.get(
    "/reports/sales",
    response_model=SalesSummaryResponse,
    dependencies=READ_ONLY,
)
def sales_summary(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _validate_date_range(date_from, date_to)
    return report_service.sales_summary(db, date_from, date_to)


@router.get(
    "/reports/purchases",
    response_model=PurchaseSummaryResponse,
    dependencies=READ_ONLY,
)
def purchase_summary(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _validate_date_range(date_from, date_to)
    return report_service.purchase_summary(db, date_from, date_to)


@router.get(
    "/reports/top-selling-products",
    response_model=list[TopSellingProductResponse],
    dependencies=READ_ONLY,
)
def top_selling_products(
    limit: int = Query(default=10, ge=1, le=50),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    _validate_date_range(date_from, date_to)
    return report_service.top_selling_products(
        db, limit=limit, date_from=date_from, date_to=date_to
    )


@router.get(
    "/reports/recent-sales-orders",
    response_model=list[RecentOrderResponse],
    dependencies=READ_ONLY,
)
def recent_sales_orders(
    limit: int = Query(default=10, ge=1, le=50),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    _validate_date_range(date_from, date_to)
    return report_service.recent_sales_orders(
        db, limit=limit, date_from=date_from, date_to=date_to
    )


@router.get(
    "/reports/recent-purchase-orders",
    response_model=list[RecentOrderResponse],
    dependencies=READ_ONLY,
)
def recent_purchase_orders(
    limit: int = Query(default=10, ge=1, le=50),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    _validate_date_range(date_from, date_to)
    return report_service.recent_purchase_orders(
        db, limit=limit, date_from=date_from, date_to=date_to
    )


@router.get("/exports/products.csv", dependencies=READ_ONLY)
def export_products(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return stream_csv_response(
        filename="products.csv",
        columns=("ID", "Name", "SKU", "Description", "Price", "Active"),
        fetch_page=lambda skip, limit: product_service.list(
            db, skip=skip, limit=limit, search=search, is_active=is_active
        ),
        serialize_row=lambda item: (
            item.id,
            item.name,
            item.sku,
            item.description,
            item.price,
            item.is_active,
        ),
    )


@router.get("/exports/inventory.csv", dependencies=READ_ONLY)
def export_inventory(
    search: str | None = Query(default=None, max_length=100),
    stock: Literal["low", "in-stock", "out-of-stock"] | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return stream_csv_response(
        filename="inventory.csv",
        columns=("ID", "Product ID", "Quantity", "Reorder Level", "Location"),
        fetch_page=lambda skip, limit: inventory_service.list(
            db, skip=skip, limit=limit, search=search, stock=stock
        ),
        serialize_row=lambda item: (
            item.id,
            item.product_id,
            item.quantity,
            item.reorder_level,
            item.warehouse_location,
        ),
    )


@router.get("/exports/customers.csv", dependencies=READ_ONLY)
def export_customers(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return stream_csv_response(
        filename="customers.csv",
        columns=("ID", "Full Name", "Email", "Phone", "Address", "Active"),
        fetch_page=lambda skip, limit: customer_service.list(
            db, skip=skip, limit=limit, search=search, is_active=is_active
        ),
        serialize_row=lambda item: (
            item.id,
            item.full_name,
            item.email,
            item.phone,
            item.address,
            item.is_active,
        ),
    )


@router.get("/exports/suppliers.csv", dependencies=READ_ONLY)
def export_suppliers(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return stream_csv_response(
        filename="suppliers.csv",
        columns=(
            "ID",
            "Company Name",
            "Contact Person",
            "Email",
            "Phone",
            "Address",
            "Active",
        ),
        fetch_page=lambda skip, limit: supplier_service.list(
            db, skip=skip, limit=limit, search=search, is_active=is_active
        ),
        serialize_row=lambda item: (
            item.id,
            item.company_name,
            item.contact_person,
            item.email,
            item.phone,
            item.address,
            item.is_active,
        ),
    )


@router.get("/exports/sales-orders.csv", dependencies=READ_ONLY)
def export_sales_orders(
    search: str | None = Query(default=None, max_length=100),
    status: SalesOrderStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
):
    _validate_date_range(date_from, date_to)
    return stream_csv_response(
        filename="sales-orders.csv",
        columns=(
            "ID",
            "Customer ID",
            "Order Number",
            "Status",
            "Total Amount",
            "Order Date (UTC)",
        ),
        fetch_page=lambda skip, limit: sales_order_service.list(
            db,
            skip=skip,
            limit=limit,
            search=search,
            status=status,
            date_from=date_from,
            date_to=date_to,
        ),
        serialize_row=lambda item: (
            item.id,
            item.customer_id,
            item.order_number,
            item.status,
            item.total_amount,
            item.order_date,
        ),
    )


@router.get("/exports/purchase-orders.csv", dependencies=READ_ONLY)
def export_purchase_orders(
    search: str | None = Query(default=None, max_length=100),
    status: PurchaseOrderStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
):
    _validate_date_range(date_from, date_to)
    return stream_csv_response(
        filename="purchase-orders.csv",
        columns=(
            "ID",
            "Supplier ID",
            "Order Number",
            "Status",
            "Total Amount",
            "Order Date (UTC)",
        ),
        fetch_page=lambda skip, limit: purchase_order_service.list(
            db,
            skip=skip,
            limit=limit,
            search=search,
            status=status,
            date_from=date_from,
            date_to=date_to,
        ),
        serialize_row=lambda item: (
            item.id,
            item.supplier_id,
            item.order_number,
            item.status,
            item.total_amount,
            item.order_date,
        ),
    )
