"""API v1 routes for SalesOrder management."""

from datetime import date
from typing import Any

from fastapi import Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.crud_router import build_crud_router
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.common import PaginatedResponse, SalesOrderStatus
from app.schemas.sales_order_schema import (
    SalesOrderCreate,
    SalesOrderDetailResponse,
    SalesOrderResponse,
    SalesOrderUpdate,
)
from app.services.sales_order_service import sales_order_service

router = build_crud_router(
    prefix="/sales-orders",
    tag="Sales Orders",
    service=sales_order_service,
    create_schema=SalesOrderCreate,
    update_schema=SalesOrderUpdate,
    response_schema=SalesOrderResponse,
    include_list_route=False,
)

paginated_sales_orders = PaginatedResponse[SalesOrderResponse]


@router.get(
    "",
    response_model=paginated_sales_orders,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Search and filter sales orders",
)
def list_sales_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    status: SalesOrderStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must not be after date_to.")
    items, total = sales_order_service.list(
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
    response_model=SalesOrderDetailResponse,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
    summary="Get sales order with its items",
)
def get_sales_order_details(
    record_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    order, items = sales_order_service.get_with_items(db, record_id)
    response = SalesOrderResponse.model_validate(order).model_dump()
    response["items"] = items
    return response
