"""API v1 router aggregating all ORBIT AI business resource endpoints."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    customers,
    employees,
    inventory,
    products,
    purchase_order_items,
    purchase_orders,
    reports,
    sales_order_items,
    sales_orders,
    suppliers,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(products.router)
api_router.include_router(inventory.router)
api_router.include_router(customers.router)
api_router.include_router(suppliers.router)
api_router.include_router(employees.router)
api_router.include_router(sales_orders.router)
api_router.include_router(sales_order_items.router)
api_router.include_router(purchase_orders.router)
api_router.include_router(purchase_order_items.router)
api_router.include_router(reports.router)
