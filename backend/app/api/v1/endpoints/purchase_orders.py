"""API v1 routes for PurchaseOrder management."""

from datetime import date
from typing import Any

from fastapi import Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PaginatedResponse, PurchaseOrderStatus
from app.schemas.purchase_order_schema import (
    PurchaseOrderCreate,
    PurchaseOrderDetailResponse,
    PurchaseOrderResponse,
    PurchaseOrderUpdate,
)
from app.services.purchase_order_service import purchase_order_service

router = build_crud_router(
    prefix="/purchase-orders",
    tag="Purchase Orders",
    service=purchase_order_service,
    create_schema=PurchaseOrderCreate,
    update_schema=PurchaseOrderUpdate,
    response_schema=PurchaseOrderResponse,
    include_list_route=False,
)

paginated_purchase_orders = PaginatedResponse[PurchaseOrderResponse]


@router.get(
    "",
    response_model=paginated_purchase_orders,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and filter purchase orders",
)
def list_purchase_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    status: PurchaseOrderStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must not be after date_to.")
    items, total = purchase_order_service.list(
        db,
        skip=skip,
        limit=limit,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.get(
    "/{record_id}/details",
    response_model=PurchaseOrderDetailResponse,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Get purchase order with its items",
)
def get_purchase_order_details(
    record_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    order, items = purchase_order_service.get_with_items(db, record_id)
    response = PurchaseOrderResponse.model_validate(order).model_dump()
    response["items"] = items
    return response
