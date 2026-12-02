"""API v1 routes for Inventory management."""

from typing import Any, Literal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, OPERATIONS_ROLES, require_roles
from app.schemas.common import PaginatedResponse
from app.schemas.inventory_schema import (
    InventoryAdjustment,
    InventoryCreate,
    InventoryResponse,
    InventoryUpdate,
)
from app.services.inventory_service import inventory_service

router = APIRouter(tags=["Inventory"])
paginated_inventory = PaginatedResponse[InventoryResponse]


@router.get(
    "/inventory/low-stock",
    response_model=paginated_inventory,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="List inventory at or below reorder level",
)
def list_low_stock(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items, total = inventory_service.list_low_stock(
        db, skip=skip, limit=limit, search=search
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.get(
    "/inventory/by-product/{product_id}",
    response_model=InventoryResponse,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Get inventory by product ID",
)
def get_inventory_by_product(
    product_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    return inventory_service.get_by_product_id(db, product_id)


@router.post(
    "/inventory/by-product/{product_id}/adjust",
    response_model=InventoryResponse,
    dependencies=[Depends(require_roles(*OPERATIONS_ROLES))],
    summary="Increase or decrease product stock",
)
def adjust_inventory(
    payload: InventoryAdjustment,
    product_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    return inventory_service.adjust_stock(
        db,
        product_id,
        payload.quantity,
        payload.direction,
    )


router.include_router(
    build_crud_router(
        prefix="/inventory",
        tag="Inventory",
        service=inventory_service,
        create_schema=InventoryCreate,
        update_schema=InventoryUpdate,
        response_schema=InventoryResponse,
        include_list_route=False,
    )
)


@router.get(
    "/inventory",
    response_model=paginated_inventory,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and filter inventory",
)
def list_inventory(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    stock: Literal["low", "in-stock", "out-of-stock"] | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items, total = inventory_service.list(
        db, skip=skip, limit=limit, search=search, stock=stock
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}
