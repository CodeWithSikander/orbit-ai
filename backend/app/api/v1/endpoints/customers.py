"""API v1 routes for Customer management."""

from typing import Any

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PaginatedResponse
from app.schemas.customer_schema import CustomerCreate, CustomerResponse, CustomerUpdate
from app.services.customer_service import customer_service

router = build_crud_router(
    prefix="/customers",
    tag="Customers",
    service=customer_service,
    create_schema=CustomerCreate,
    update_schema=CustomerUpdate,
    response_schema=CustomerResponse,
    include_list_route=False,
)

paginated_customers = PaginatedResponse[CustomerResponse]


@router.get(
    "",
    response_model=paginated_customers,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and list customers",
)
def list_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items, total = customer_service.list(
        db, skip=skip, limit=limit, search=search, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}
