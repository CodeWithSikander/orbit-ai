"""Reusable base CRUD service and shared transaction/validation helpers."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, DatabaseAppError, NotFoundError

ModelT = TypeVar("ModelT")
CreateSchemaT = TypeVar("CreateSchemaT", bound=BaseModel)
UpdateSchemaT = TypeVar("UpdateSchemaT", bound=BaseModel)


def quantize_money(value: Decimal) -> Decimal:
    """Round a monetary Decimal value to 2 decimal places."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ensure_exists(db: Session, model: type[Any], record_id: int, label: str) -> Any:
    """Fetch a required record by primary key or raise NotFoundError."""
    instance = db.get(model, record_id)
    if instance is None:
        raise NotFoundError(f"{label} with id={record_id} was not found.")
    return instance


def ensure_unique_field(
    db: Session,
    model: type[Any],
    field_name: str,
    value: Any,
    label: str,
    exclude_id: int | None = None,
) -> None:
    """Ensure no existing row holds the same value for a unique column."""
    if value is None:
        return
    column = getattr(model, field_name)
    stmt = select(model).where(column == value)
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"{label} with {field_name}='{value}' already exists.")


def ensure_no_references(
    db: Session,
    record_id: int,
    label: str,
    checks: tuple[tuple[type[Any], str, str], ...],
) -> None:
    """Prevent deletion when dependent records reference this record."""
    for child_model, fk_attr, child_label in checks:
        fk_col = getattr(child_model, fk_attr)
        ref_count = db.execute(
            select(func.count()).select_from(child_model).where(fk_col == record_id)
        ).scalar_one()
        if ref_count > 0:
            raise ConflictError(
                f"Cannot delete {label} id={record_id} because it is referenced by "
                f"{ref_count} {child_label} record(s)."
            )


def commit_session(db: Session) -> None:
    """Commit the current transaction with consistent rollback and error translation."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Operation violates a database uniqueness or foreign-key constraint.") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseAppError("Database operation failed.") from exc


def list_filtered_records(
    db: Session,
    model: type[Any],
    *,
    skip: int,
    limit: int,
    search: str | None = None,
    search_columns: tuple[Any, ...] = (),
    filters: tuple[Any, ...] = (),
    joins: tuple[tuple[type[Any], Any], ...] = (),
) -> tuple[list[Any], int]:
    """Apply database-side search/filtering and return a paginated result."""
    conditions = list(filters)
    normalized_search = search.strip() if search else ""
    if normalized_search and search_columns:
        escaped_search = (
            normalized_search.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped_search}%"
        conditions.append(
            or_(*(column.ilike(search_pattern, escape="\\") for column in search_columns))
        )

    statement = select(model)
    count_statement = select(func.count()).select_from(model)
    for joined_model, on_clause in joins:
        statement = statement.join(joined_model, on_clause)
        count_statement = count_statement.join(joined_model, on_clause)
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)

    total = db.execute(count_statement).scalar_one()
    items = list(
        db.execute(
            statement.order_by(model.id).offset(skip).limit(limit)
        )
        .scalars()
        .all()
    )
    return items, total


class BaseCRUDService(Generic[ModelT, CreateSchemaT, UpdateSchemaT]):
    """
    Generic CRUD service encapsulating standard SQLAlchemy persistence operations.

    Subclasses inherit `get_by_id`, `list`, `create`, `update`, and `delete`,
    and can override hooks (`_before_create`, `_before_update`, `_before_delete`,
    `_after_mutation`) for domain-specific rules without duplicating boilerplate.
    """

    model: type[ModelT]
    resource_name: str

    def get_by_id(self, db: Session, record_id: int) -> ModelT:
        """Retrieve a single record by primary key or raise NotFoundError."""
        return ensure_exists(db, self.model, record_id, self.resource_name)

    def list(self, db: Session, skip: int = 0, limit: int = 20) -> tuple[list[ModelT], int]:
        """Return a paginated slice of records and total row count."""
        total = db.execute(select(func.count()).select_from(self.model)).scalar_one()
        stmt = select(self.model).order_by(self.model.id).offset(skip).limit(limit)
        items = list(db.execute(stmt).scalars().all())
        return items, total

    def list_filtered(
        self,
        db: Session,
        *,
        skip: int,
        limit: int,
        search: str | None = None,
        search_columns: tuple[Any, ...] = (),
        filters: tuple[Any, ...] = (),
        joins: tuple[tuple[type[Any], Any], ...] = (),
    ) -> tuple[list[ModelT], int]:
        """Return a filtered page while counting and slicing in the database."""
        items, total = list_filtered_records(
            db,
            self.model,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=search_columns,
            filters=filters,
            joins=joins,
        )
        return items, total

    def _prepare_create_data(self, db: Session, payload: CreateSchemaT) -> dict[str, Any]:
        return payload.model_dump()

    def _prepare_update_data(
        self, db: Session, instance: ModelT, payload: UpdateSchemaT
    ) -> dict[str, Any]:
        return payload.model_dump(exclude_unset=True)

    def _before_delete(self, db: Session, instance: ModelT) -> None:
        return None

    def _after_commit(self, db: Session, instance: ModelT) -> None:
        return None

    def create(self, db: Session, payload: CreateSchemaT) -> ModelT:
        """Validate, persist, and return a newly created record."""
        data = self._prepare_create_data(db, payload)
        instance = self.model(**data)
        db.add(instance)
        commit_session(db)
        db.refresh(instance)
        return instance

    def update(self, db: Session, record_id: int, payload: UpdateSchemaT) -> ModelT:
        """Apply partial updates to an existing record inside a transaction."""
        instance = self.get_by_id(db, record_id)
        updates = self._prepare_update_data(db, instance, payload)
        for field, value in updates.items():
            setattr(instance, field, value)
        commit_session(db)
        db.refresh(instance)
        return instance

    def delete(self, db: Session, record_id: int) -> None:
        """Delete an existing record if no relationship constraints prevent it."""
        instance = self.get_by_id(db, record_id)
        self._before_delete(db, instance)
        db.delete(instance)
        commit_session(db)
