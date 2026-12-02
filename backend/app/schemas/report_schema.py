"""Response schemas for read-only business reports."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class InventorySummaryResponse(BaseModel):
    total_products: int
    active_products: int
    inventory_records: int
    low_stock_items: int
    out_of_stock_items: int


class SalesSummaryResponse(BaseModel):
    date_from: date | None
    date_to: date | None
    total_orders: int
    status_counts: dict[str, int]
    completed_sales_value: Decimal


class PurchaseSummaryResponse(BaseModel):
    date_from: date | None
    date_to: date | None
    total_orders: int
    status_counts: dict[str, int]
    received_purchase_value: Decimal


class RecentOrderResponse(BaseModel):
    order_id: int
    order_number: str
    party_name: str
    status: str
    total_amount: Decimal
    order_date: datetime


class TopSellingProductResponse(BaseModel):
    product_id: int
    name: str
    sku: str
    units_sold: int
    sales_value: Decimal
