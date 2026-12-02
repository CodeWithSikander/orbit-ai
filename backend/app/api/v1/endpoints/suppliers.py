"""API v1 routes for Supplier management."""

from typing import Any

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PaginatedResponse
from app.schemas.supplier_schema import SupplierCreate, SupplierResponse, SupplierUpdate
from app.services.supplier_service import supplier_service

router = build_crud_router(
    prefix="/suppliers",
    tag="Suppliers",
    service=supplier_service,
    create_schema=SupplierCreate,
    update_schema=SupplierUpdate,
    response_schema=SupplierResponse,
    include_list_route=False,
)

paginated_suppliers = PaginatedResponse[SupplierResponse]


@router.get(
    "",
    response_model=paginated_suppliers,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and list suppliers",
)
def list_suppliers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items, total = supplier_service.list(
        db, skip=skip, limit=limit, search=search, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}
