"""Reusable FastAPI CRUD router factory with RBAC protection."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Path, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.rbac import ALL_ROLES, OPERATIONS_ROLES, require_roles
from app.schemas.common import PaginatedResponse
from app.services.base_service import BaseCRUDService


def build_crud_router(
    *,
    prefix: str,
    tag: str,
    service: BaseCRUDService[Any, Any, Any],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    response_schema: type[BaseModel],
    include_list_route: bool = True,
    read_roles: tuple[str, ...] = ALL_ROLES,
    write_roles: tuple[str, ...] = OPERATIONS_ROLES,
    delete_roles: tuple[str, ...] = OPERATIONS_ROLES,
) -> APIRouter:
    """Create a role-protected REST CRUD APIRouter wired to a service instance."""
    router = APIRouter(prefix=prefix, tags=[tag])
    paginated_model = PaginatedResponse[response_schema]  # type: ignore[valid-type]

    @router.post(
        "",
        response_model=response_schema,
        status_code=status.HTTP_201_CREATED,
        summary=f"Create {service.resource_name}",
        dependencies=[Depends(require_roles(*write_roles))],
    )
    def create_item(
        payload: create_schema,  # type: ignore[valid-type]
        db: Session = Depends(get_db),
    ) -> Any:
        return service.create(db, payload)

    if include_list_route:
        @router.get(
            "",
            response_model=paginated_model,
            status_code=status.HTTP_200_OK,
            summary=f"List {service.resource_name} records",
            dependencies=[Depends(require_roles(*read_roles))],
        )
        def list_items(
            skip: int = Query(default=0, ge=0),
            limit: int = Query(default=20, ge=1, le=100),
            db: Session = Depends(get_db),
        ) -> dict[str, Any]:
            items, total = service.list(db, skip=skip, limit=limit)
            return {"items": items, "total": total, "skip": skip, "limit": limit}

    @router.get(
        "/{record_id}",
        response_model=response_schema,
        status_code=status.HTTP_200_OK,
        summary=f"Get {service.resource_name} by ID",
        dependencies=[Depends(require_roles(*read_roles))],
    )
    def get_item(
        record_id: int = Path(..., gt=0),
        db: Session = Depends(get_db),
    ) -> Any:
        return service.get_by_id(db, record_id)

    def _update_item(
        record_id: int = Path(..., gt=0),
        payload: update_schema = Body(...),  # type: ignore[valid-type]
        db: Session = Depends(get_db),
    ) -> Any:
        return service.update(db, record_id, payload)

    router.add_api_route(
        "/{record_id}",
        _update_item,
        methods=["PATCH"],
        response_model=response_schema,
        status_code=status.HTTP_200_OK,
        summary=f"Partially update {service.resource_name}",
        dependencies=[Depends(require_roles(*write_roles))],
    )
    router.add_api_route(
        "/{record_id}",
        _update_item,
        methods=["PUT"],
        response_model=response_schema,
        status_code=status.HTTP_200_OK,
        summary=f"Update {service.resource_name}",
        dependencies=[Depends(require_roles(*write_roles))],
    )

    @router.delete(
        "/{record_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        summary=f"Delete {service.resource_name}",
        dependencies=[Depends(require_roles(*delete_roles))],
    )
    def delete_item(
        record_id: int = Path(..., gt=0),
        db: Session = Depends(get_db),
    ) -> Response:
        service.delete(db, record_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
