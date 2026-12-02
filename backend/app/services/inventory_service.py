"""Service layer for Inventory CRUD enforcing one-to-one product ownership."""

from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    DatabaseAppError,
    NotFoundError,
    ValidationAppError,
)
from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.schemas.inventory_schema import InventoryCreate, InventoryUpdate
from app.services.base_service import (
    BaseCRUDService,
    commit_session,
    ensure_exists,
    ensure_unique_field,
)


class InventoryService(BaseCRUDService[InventoryModel, InventoryCreate, InventoryUpdate]):
    """Business logic and CRUD operations for inventory records."""

    model = InventoryModel
    resource_name = "Inventory"

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        stock: Literal["low", "in-stock", "out-of-stock"] | None = None,
    ) -> tuple[list[InventoryModel], int]:
        filters: tuple[Any, ...] = ()
        if stock == "low":
            filters = (InventoryModel.quantity <= InventoryModel.reorder_level,)
        elif stock == "in-stock":
            filters = (InventoryModel.quantity > 0,)
        elif stock == "out-of-stock":
            filters = (InventoryModel.quantity == 0,)
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=(
                ProductModel.name,
                ProductModel.sku,
                InventoryModel.warehouse_location,
            ),
            filters=filters,
            joins=((ProductModel, InventoryModel.product_id == ProductModel.id),),
        )

    def _prepare_create_data(self, db: Session, payload: InventoryCreate) -> dict[str, Any]:
        ensure_exists(db, ProductModel, payload.product_id, "Product")
        ensure_unique_field(
            db, InventoryModel, "product_id", payload.product_id, self.resource_name
        )
        return payload.model_dump()

    def get_by_product_id(self, db: Session, product_id: int) -> InventoryModel:
        ensure_exists(db, ProductModel, product_id, "Product")
        inventory = db.execute(
            select(InventoryModel).where(InventoryModel.product_id == product_id)
        ).scalar_one_or_none()
        if inventory is None:
            raise NotFoundError(f"Inventory for product id={product_id} was not found.")
        return inventory

    def list_low_stock(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
    ) -> tuple[list[InventoryModel], int]:
        low_stock_condition = InventoryModel.quantity <= InventoryModel.reorder_level
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=(
                ProductModel.name,
                ProductModel.sku,
                InventoryModel.warehouse_location,
            ),
            filters=(low_stock_condition,),
            joins=((ProductModel, InventoryModel.product_id == ProductModel.id),),
        )

    def adjust_stock(
        self,
        db: Session,
        product_id: int,
        quantity: int,
        direction: str,
        *,
        commit: bool = True,
    ) -> InventoryModel:
        if quantity <= 0:
            raise ValidationAppError("Adjustment quantity must be greater than zero.")
        if direction not in {"increase", "decrease"}:
            raise ValidationAppError("Direction must be 'increase' or 'decrease'.")

        inventory = self.get_by_product_id(db, product_id)
        statement = update(InventoryModel).where(InventoryModel.id == inventory.id)
        if direction == "decrease":
            statement = statement.where(InventoryModel.quantity >= quantity)
            updated_quantity = InventoryModel.quantity - quantity
        else:
            updated_quantity = InventoryModel.quantity + quantity

        try:
            result = db.execute(
                statement.values(quantity=updated_quantity).execution_options(
                    synchronize_session=False
                )
            )
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(
                "Inventory adjustment violates a database constraint."
            ) from exc
        except SQLAlchemyError as exc:
            db.rollback()
            raise DatabaseAppError("Inventory adjustment failed.") from exc

        if result.rowcount != 1:
            db.rollback()
            existing_id = db.execute(
                select(InventoryModel.id).where(InventoryModel.id == inventory.id)
            ).scalar_one_or_none()
            if existing_id is None:
                raise NotFoundError(
                    f"Inventory for product id={product_id} was not found."
                )
            raise ValidationAppError("Stock reduction cannot produce negative inventory.")

        if commit:
            commit_session(db)
        db.refresh(inventory)
        return inventory


inventory_service = InventoryService()
