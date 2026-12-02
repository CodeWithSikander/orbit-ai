"""API v1 routes for Product management."""

from typing import Any

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PaginatedResponse
from app.schemas.product_schema import ProductCreate, ProductResponse, ProductUpdate
from app.services.product_service import product_service

router = build_crud_router(
    prefix="/products",
    tag="Products",
    service=product_service,
    create_schema=ProductCreate,
    update_schema=ProductUpdate,
    response_schema=ProductResponse,
    include_list_route=False,
)

paginated_products = PaginatedResponse[ProductResponse]


@router.get(
    "",
    response_model=paginated_products,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and list products",
)
def list_products(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items, total = product_service.list(
        db, skip=skip, limit=limit, search=search, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}
