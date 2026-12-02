"""Service layer for Employee CRUD operations."""

from typing import Any

from sqlalchemy.orm import Session

from app.models.employee_model import EmployeeModel
from app.schemas.employee_schema import EmployeeCreate, EmployeeUpdate
from app.services.base_service import BaseCRUDService, ensure_unique_field


class EmployeeService(BaseCRUDService[EmployeeModel, EmployeeCreate, EmployeeUpdate]):
    """Business logic and CRUD operations for employees."""

    model = EmployeeModel
    resource_name = "Employee"

    def _prepare_create_data(self, db: Session, payload: EmployeeCreate) -> dict[str, Any]:
        ensure_unique_field(db, EmployeeModel, "email", payload.email, self.resource_name)
        return payload.model_dump()

    def _prepare_update_data(
        self, db: Session, instance: EmployeeModel, payload: EmployeeUpdate
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        if "email" in updates:
            ensure_unique_field(
                db,
                EmployeeModel,
                "email",
                updates["email"],
                self.resource_name,
                exclude_id=instance.id,
            )
        return updates


employee_service = EmployeeService()
