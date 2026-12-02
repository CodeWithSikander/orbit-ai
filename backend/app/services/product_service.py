"""Service layer for Product CRUD and uniqueness/relationship rules."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.models.purchase_order_item_model import PurchaseOrderItemModel
from app.models.sales_order_item_model import SalesOrderItemModel
from app.schemas.product_schema import ProductCreate, ProductUpdate
from app.services.base_service import (
    BaseCRUDService,
    ensure_no_references,
    ensure_unique_field,
)


class ProductService(BaseCRUDService[ProductModel, ProductCreate, ProductUpdate]):
    """Business logic and CRUD operations for products."""

    model = ProductModel
    resource_name = "Product"

    def count_active(self, db: Session) -> int:
        """Return the exact number of active products."""
        return db.execute(
            select(func.count())
            .select_from(ProductModel)
            .where(ProductModel.is_active.is_(True))
        ).scalar_one()

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[ProductModel], int]:
        filters = (
            (ProductModel.is_active.is_(is_active),)
            if is_active is not None
            else ()
        )
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=(
                ProductModel.name,
                ProductModel.sku,
                ProductModel.description,
            ),
            filters=filters,
        )

    def _prepare_create_data(self, db: Session, payload: ProductCreate) -> dict[str, Any]:
        ensure_unique_field(db, ProductModel, "sku", payload.sku, self.resource_name)
        return payload.model_dump()

    def _prepare_update_data(
        self, db: Session, instance: ProductModel, payload: ProductUpdate
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        if "sku" in updates:
            ensure_unique_field(
                db,
                ProductModel,
                "sku",
                updates["sku"],
                self.resource_name,
                exclude_id=instance.id,
            )
        return updates

    def _before_delete(self, db: Session, instance: ProductModel) -> None:
        ensure_no_references(
            db,
            instance.id,
            self.resource_name,
            (
                (InventoryModel, "product_id", "inventory"),
                (SalesOrderItemModel, "product_id", "sales order item"),
                (PurchaseOrderItemModel, "product_id", "purchase order item"),
            ),
        )


product_service = ProductService()
