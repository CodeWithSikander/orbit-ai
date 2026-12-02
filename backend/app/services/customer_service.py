"""Service layer for Customer CRUD operations."""

from typing import Any

from sqlalchemy.orm import Session

from app.models.customer_model import CustomerModel
from app.models.sales_order_model import SalesOrderModel
from app.schemas.customer_schema import CustomerCreate, CustomerUpdate
from app.services.base_service import (
    BaseCRUDService,
    ensure_no_references,
    ensure_unique_field,
)


class CustomerService(BaseCRUDService[CustomerModel, CustomerCreate, CustomerUpdate]):
    """Business logic and CRUD operations for customers."""

    model = CustomerModel
    resource_name = "Customer"

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[CustomerModel], int]:
        filters = (
            (CustomerModel.is_active.is_(is_active),)
            if is_active is not None
            else ()
        )
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=(
                CustomerModel.full_name,
                CustomerModel.email,
                CustomerModel.phone,
            ),
            filters=filters,
        )

    def _prepare_create_data(self, db: Session, payload: CustomerCreate) -> dict[str, Any]:
        ensure_unique_field(db, CustomerModel, "email", payload.email, self.resource_name)
        return payload.model_dump()

    def _prepare_update_data(
        self, db: Session, instance: CustomerModel, payload: CustomerUpdate
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        if "email" in updates:
            ensure_unique_field(
                db,
                CustomerModel,
                "email",
                updates["email"],
                self.resource_name,
                exclude_id=instance.id,
            )
        return updates

    def _before_delete(self, db: Session, instance: CustomerModel) -> None:
        ensure_no_references(
            db,
            instance.id,
            self.resource_name,
            ((SalesOrderModel, "customer_id", "sales order"),),
        )


customer_service = CustomerService()
