"""Fixed, schema-validated read-only tools for business data retrieval."""

from dataclasses import dataclass
from typing import Any, Callable, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError
from app.schemas.common import PurchaseOrderStatus, SalesOrderStatus
from app.services.customer_service import customer_service
from app.services.inventory_service import inventory_service
from app.services.product_service import product_service
from app.services.purchase_order_service import purchase_order_service
from app.services.sales_order_service import sales_order_service
from app.services.supplier_service import supplier_service


class _StrictArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ProductArguments(_StrictArguments):
    product_id: int | None = Field(default=None, gt=0)
    limit: int = Field(default=5, ge=1, le=10)


class InventoryArguments(_StrictArguments):
    low_stock_only: bool = False
    limit: int = Field(default=5, ge=1, le=10)


class SummaryArguments(_StrictArguments):
    limit: int = Field(default=5, ge=1, le=10)


@dataclass(frozen=True)
class _Tool:
    name: str
    description: str
    arguments: type[BaseModel]
    schema: dict[str, Any]
    handler: Callable[[Session, BaseModel], dict[str, Any]]


class InvalidAssistantToolCall(AppError):
    """Raised when a model requests an unknown tool or invalid tool arguments."""

    status_code = 502


class ReadOnlyBusinessTools:
    """Allowlisted tools that only call existing service-layer read methods."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._tools = {
            tool.name: tool
            for tool in (
                _Tool(
                    name="get_products",
                    description=(
                        "Return total and active product counts with a small page of "
                        "product records, or retrieve one product by ID."
                    ),
                    arguments=ProductArguments,
                    schema={
                        "type": "OBJECT",
                        "properties": {
                            "product_id": {
                                "type": "INTEGER",
                                "description": "Optional positive product ID.",
                            },
                            "limit": {
                                "type": "INTEGER",
                                "description": "Maximum number of products, from 1 to 10.",
                            },
                        },
                    },
                    handler=self._get_products,
                ),
                _Tool(
                    name="get_inventory_summary",
                    description=(
                        "Return inventory quantities and the total low-stock count. "
                        "Optionally restrict the small result page to low-stock items."
                    ),
                    arguments=InventoryArguments,
                    schema={
                        "type": "OBJECT",
                        "properties": {
                            "low_stock_only": {
                                "type": "BOOLEAN",
                                "description": "Whether to list only low-stock records.",
                            },
                            "limit": {
                                "type": "INTEGER",
                                "description": "Maximum number of records, from 1 to 10.",
                            },
                        },
                    },
                    handler=self._get_inventory_summary,
                ),
                _Tool(
                    name="get_customer_summary",
                    description="Return the customer count and a small page of customer names and active states.",
                    arguments=SummaryArguments,
                    schema=self._limit_schema(),
                    handler=self._get_customer_summary,
                ),
                _Tool(
                    name="get_supplier_summary",
                    description="Return the supplier count and a small page of supplier names and active states.",
                    arguments=SummaryArguments,
                    schema=self._limit_schema(),
                    handler=self._get_supplier_summary,
                ),
                _Tool(
                    name="get_sales_order_summary",
                    description="Return the sales order count and a small page of order numbers, totals, and statuses.",
                    arguments=SummaryArguments,
                    schema=self._limit_schema(),
                    handler=self._get_sales_order_summary,
                ),
                _Tool(
                    name="get_purchase_order_summary",
                    description="Return the purchase order count and a small page of order numbers, totals, and statuses.",
                    arguments=SummaryArguments,
                    schema=self._limit_schema(),
                    handler=self._get_purchase_order_summary,
                ),
            )
        }

    @staticmethod
    def _limit_schema() -> dict[str, Any]:
        return {
            "type": "OBJECT",
            "properties": {
                "limit": {
                    "type": "INTEGER",
                    "description": "Maximum number of records, from 1 to 10.",
                }
            },
        }

    @property
    def names(self) -> tuple[str, ...]:
        """Return the names of the fixed allowlisted tools."""
        return tuple(self._tools)

    def declarations(self) -> list[dict[str, Any]]:
        """Return Gemini-compatible declarations for the fixed tool allowlist."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.schema,
            }
            for tool in self._tools.values()
        ]

    def execute(self, name: str, arguments: Any) -> dict[str, Any]:
        """Validate and execute one allowlisted read-only tool."""
        tool = self._tools.get(name)
        if tool is None:
            raise InvalidAssistantToolCall("The assistant requested an unknown tool.")

        try:
            validated = tool.arguments.model_validate(arguments)
        except (ValidationError, TypeError, ValueError):
            raise InvalidAssistantToolCall(
                "The assistant supplied invalid tool arguments."
            ) from None

        try:
            return tool.handler(self._db, validated)
        except NotFoundError:
            return {"error": "The requested business record was not found."}
        except AppError:
            raise

    @staticmethod
    def _get_products(db: Session, args: BaseModel) -> dict[str, Any]:
        request = ProductArguments.model_validate(args)
        if request.product_id is not None:
            product = product_service.get_by_id(db, request.product_id)
            return {
                "product": {
                    "id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "price": str(product.price),
                    "is_active": product.is_active,
                }
            }

        products, total = product_service.list(db, skip=0, limit=request.limit)
        return {
            "total": total,
            "available_count": product_service.count_active(db),
            "items": [
                {
                    "id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "price": str(product.price),
                    "is_active": product.is_active,
                }
                for product in products
            ],
        }

    @staticmethod
    def _get_inventory_summary(db: Session, args: BaseModel) -> dict[str, Any]:
        request = InventoryArguments.model_validate(args)
        if request.low_stock_only:
            records, matching_count = inventory_service.list_low_stock(
                db, skip=0, limit=request.limit
            )
        else:
            records, matching_count = inventory_service.list(
                db, skip=0, limit=request.limit
            )
        _, low_stock_count = inventory_service.list_low_stock(db, skip=0, limit=1)
        return {
            "matching_count": matching_count,
            "low_stock_count": low_stock_count,
            "low_stock_only": request.low_stock_only,
            "items": [
                {
                    "product_id": record.product_id,
                    "quantity": record.quantity,
                    "reorder_level": record.reorder_level,
                    "is_low_stock": record.quantity <= record.reorder_level,
                }
                for record in records
            ],
        }

    @staticmethod
    def _get_customer_summary(db: Session, args: BaseModel) -> dict[str, Any]:
        request = SummaryArguments.model_validate(args)
        records, total = customer_service.list(db, skip=0, limit=request.limit)
        return {
            "total": total,
            "items": [
                {
                    "id": record.id,
                    "full_name": record.full_name,
                    "is_active": record.is_active,
                }
                for record in records
            ],
        }

    @staticmethod
    def _get_supplier_summary(db: Session, args: BaseModel) -> dict[str, Any]:
        request = SummaryArguments.model_validate(args)
        records, total = supplier_service.list(db, skip=0, limit=request.limit)
        return {
            "total": total,
            "items": [
                {
                    "id": record.id,
                    "company_name": record.company_name,
                    "is_active": record.is_active,
                }
                for record in records
            ],
        }

    @staticmethod
    def _get_sales_order_summary(db: Session, args: BaseModel) -> dict[str, Any]:
        request = SummaryArguments.model_validate(args)
        records, total = sales_order_service.list(db, skip=0, limit=request.limit)
        status_counts = sales_order_service.count_by_status(db)
        for order_status in get_args(SalesOrderStatus):
            status_counts.setdefault(order_status, 0)
        return {
            "total": total,
            "status_counts": status_counts,
            "items": [
                {
                    "id": record.id,
                    "order_number": record.order_number,
                    "status": record.status,
                    "total_amount": str(record.total_amount),
                    "order_date": record.order_date.isoformat(),
                }
                for record in records
            ],
        }

    @staticmethod
    def _get_purchase_order_summary(db: Session, args: BaseModel) -> dict[str, Any]:
        request = SummaryArguments.model_validate(args)
        records, total = purchase_order_service.list(
            db, skip=0, limit=request.limit
        )
        status_counts = purchase_order_service.count_by_status(db)
        for order_status in get_args(PurchaseOrderStatus):
            status_counts.setdefault(order_status, 0)
        return {
            "total": total,
            "status_counts": status_counts,
            "items": [
                {
                    "id": record.id,
                    "order_number": record.order_number,
                    "status": record.status,
                    "total_amount": str(record.total_amount),
                    "order_date": record.order_date.isoformat(),
                }
                for record in records
            ],
        }
