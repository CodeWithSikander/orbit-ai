"""Service layer for Supplier CRUD operations."""

from typing import Any

from sqlalchemy.orm import Session

from app.models.purchase_order_model import PurchaseOrderModel
from app.models.supplier_model import SupplierModel
from app.schemas.supplier_schema import SupplierCreate, SupplierUpdate
from app.services.base_service import (
    BaseCRUDService,
    ensure_no_references,
    ensure_unique_field,
)


class SupplierService(BaseCRUDService[SupplierModel, SupplierCreate, SupplierUpdate]):
    """Business logic and CRUD operations for suppliers."""

    model = SupplierModel
    resource_name = "Supplier"

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[SupplierModel], int]:
        filters = (
            (SupplierModel.is_active.is_(is_active),)
            if is_active is not None
            else ()
        )
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=(
                SupplierModel.company_name,
                SupplierModel.contact_person,
                SupplierModel.email,
                SupplierModel.phone,
            ),
            filters=filters,
        )

    def _prepare_create_data(self, db: Session, payload: SupplierCreate) -> dict[str, Any]:
        ensure_unique_field(db, SupplierModel, "email", payload.email, self.resource_name)
        return payload.model_dump()

    def _prepare_update_data(
        self, db: Session, instance: SupplierModel, payload: SupplierUpdate
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        if "email" in updates:
            ensure_unique_field(
                db,
                SupplierModel,
                "email",
                updates["email"],
                self.resource_name,
                exclude_id=instance.id,
            )
        return updates

    def _before_delete(self, db: Session, instance: SupplierModel) -> None:
        ensure_no_references(
            db,
            instance.id,
            self.resource_name,
            ((PurchaseOrderModel, "supplier_id", "purchase order"),),
        )


supplier_service = SupplierService()
