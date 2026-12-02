"""API v1 routes for Employee management (Admin-only mutations)."""

from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ADMIN_ONLY_ROLES, ALL_ROLES
from app.schemas.employee_schema import EmployeeCreate, EmployeeResponse, EmployeeUpdate
from app.services.employee_service import employee_service

router = build_crud_router(
    prefix="/employees",
    tag="Employees",
    service=employee_service,
    create_schema=EmployeeCreate,
    update_schema=EmployeeUpdate,
    response_schema=EmployeeResponse,
    read_roles=ALL_ROLES,
    write_roles=ADMIN_ONLY_ROLES,
    delete_roles=ADMIN_ONLY_ROLES,
)
