"""Shared base services for order headers and order line items."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AppError,
    ConflictError,
    DatabaseAppError,
    NotFoundError,
    ValidationAppError,
)
from app.models.product_model import ProductModel
from app.services.base_service import (
    BaseCRUDService,
    commit_session,
    ensure_exists,
    ensure_no_references,
    ensure_unique_field,
    quantize_money,
)

OrderT = TypeVar("OrderT")
ItemT = TypeVar("ItemT")
CreateT = TypeVar("CreateT", bound=BaseModel)
UpdateT = TypeVar("UpdateT", bound=BaseModel)


def order_date_filters(
    order_model: type[Any],
    date_from: date | None,
    date_to: date | None,
) -> tuple[Any, ...]:
    """Build inclusive UTC calendar-date filters for an order timestamp."""
    filters: list[Any] = []
    if date_from is not None:
        filters.append(
            order_model.order_date
            >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        if date_to == date.max:
            filters.append(
                order_model.order_date
                <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
            )
        else:
            filters.append(
                order_model.order_date
                < datetime.combine(
                    date_to + timedelta(days=1),
                    time.min,
                    tzinfo=timezone.utc,
                )
            )
    return tuple(filters)


def recalculate_order_total(
    db: Session,
    order_model: type[Any],
    item_model: type[Any],
    item_order_fk: str,
    order_id: int,
) -> Decimal:
    """Recompute an order's total_amount from the sum of its item subtotals."""
    fk_col = getattr(item_model, item_order_fk)
    total = db.execute(
        select(func.coalesce(func.sum(item_model.subtotal), Decimal("0.00"))).where(
            fk_col == order_id
        )
    ).scalar_one()
    quantized_total = quantize_money(Decimal(total))
    order = db.get(order_model, order_id)
    if order is not None:
        order.total_amount = quantized_total
    return quantized_total


class BaseOrderService(BaseCRUDService[OrderT, CreateT, UpdateT]):
    """Shared CRUD logic for SalesOrder and PurchaseOrder headers."""

    status_transitions: dict[str, tuple[str, ...]] = {}
    party_model: type[Any]
    party_fk_field: str
    party_label: str
    party_search_fields: tuple[str, ...]
    item_model: type[Any]
    item_order_fk: str
    item_label: str

    def list(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[OrderT], int]:
        filters = list(order_date_filters(self.model, date_from, date_to))
        if status is not None:
            filters.append(self.model.status == status)
        join_condition = (
            getattr(self.model, self.party_fk_field) == self.party_model.id
        )
        search_columns = (
            self.model.order_number,
            *(getattr(self.party_model, field) for field in self.party_search_fields),
        )
        return self.list_filtered(
            db,
            skip=skip,
            limit=limit,
            search=search,
            search_columns=search_columns,
            filters=tuple(filters),
            joins=((self.party_model, join_condition),),
        )

    def count_by_status(self, db: Session) -> dict[str, int]:
        """Return exact order counts grouped by their stored lifecycle status."""
        rows = db.execute(
            select(self.model.status, func.count()).group_by(self.model.status)
        ).all()
        return {order_status: count for order_status, count in rows}

    def get_with_items(
        self, db: Session, record_id: int
    ) -> tuple[OrderT, list[Any]]:
        instance = self.get_by_id(db, record_id)
        order_fk = getattr(self.item_model, self.item_order_fk)
        items = list(
            db.execute(
                select(self.item_model)
                .where(order_fk == record_id)
                .order_by(self.item_model.id)
            )
            .scalars()
            .all()
        )
        return instance, items

    def _prepare_create_data(self, db: Session, payload: CreateT) -> dict[str, Any]:
        data = payload.model_dump()
        if data.get("status", "pending") != "pending":
            raise ValidationAppError("New orders must start in pending status.")
        ensure_exists(db, self.party_model, data[self.party_fk_field], self.party_label)
        ensure_unique_field(
            db, self.model, "order_number", data["order_number"], self.resource_name
        )
        if data.get("order_date") is None:
            data["order_date"] = datetime.now(timezone.utc)
        data["total_amount"] = Decimal("0.00")
        return data

    def _prepare_update_data(
        self, db: Session, instance: OrderT, payload: UpdateT
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        if self.party_fk_field in updates:
            ensure_exists(
                db, self.party_model, updates[self.party_fk_field], self.party_label
            )
        if "order_number" in updates:
            ensure_unique_field(
                db,
                self.model,
                "order_number",
                updates["order_number"],
                self.resource_name,
                exclude_id=instance.id,
            )
        return updates

    def _before_status_update(
        self, db: Session, instance: OrderT, new_status: str
    ) -> None:
        return None

    def update(self, db: Session, record_id: int, payload: UpdateT) -> OrderT:
        instance = db.execute(
            select(self.model)
            .where(self.model.id == record_id)
            .execution_options(populate_existing=True)
            .with_for_update()
        ).scalar_one_or_none()
        if instance is None:
            raise NotFoundError(
                f"{self.resource_name} with id={record_id} was not found."
            )
        updates = self._prepare_update_data(db, instance, payload)
        new_status = updates.get("status")
        if new_status is not None and new_status != instance.status:
            try:
                allowed = self.status_transitions.get(instance.status, ())
                if new_status not in allowed:
                    raise ValidationAppError(
                        f"Cannot change {self.resource_name} status from "
                        f"'{instance.status}' to '{new_status}'."
                    )
                self._before_status_update(db, instance, new_status)
            except AppError:
                db.rollback()
                raise
            except SQLAlchemyError as exc:
                db.rollback()
                raise DatabaseAppError("Order status update failed.") from exc

        for field, value in updates.items():
            setattr(instance, field, value)

        commit_session(db)
        db.refresh(instance)
        return instance

    def _before_delete(self, db: Session, instance: OrderT) -> None:
        ensure_no_references(
            db,
            instance.id,
            self.resource_name,
            ((self.item_model, self.item_order_fk, self.item_label),),
        )


class BaseOrderItemService(BaseCRUDService[ItemT, CreateT, UpdateT]):
    """Shared CRUD and total-recalculation logic for order line items."""

    order_model: type[Any]
    order_fk_field: str
    order_label: str
    unit_amount_field: str
    allow_product_price_default: bool = False
    mutable_order_statuses: tuple[str, ...] = ()

    def _ensure_order_items_mutable(self, db: Session, order_id: int) -> None:
        order = db.execute(
            select(self.order_model)
            .where(self.order_model.id == order_id)
            .execution_options(populate_existing=True)
            .with_for_update()
        ).scalar_one_or_none()
        if order is None:
            raise NotFoundError(
                f"{self.order_label} with id={order_id} was not found."
            )
        if order.status not in self.mutable_order_statuses:
            raise ValidationAppError(
                f"Cannot modify order items while the order is '{order.status}'."
            )

    def _validate_qty_and_amount(self, quantity: int, unit_amount: Decimal) -> None:
        if quantity <= 0:
            raise ValidationAppError("Quantity must be greater than zero.")
        if unit_amount < Decimal("0.00"):
            raise ValidationAppError(f"{self.unit_amount_field} cannot be negative.")

    def _flush_recalculate_and_commit(self, db: Session, order_id: int) -> None:
        try:
            db.flush()
            recalculate_order_total(
                db,
                self.order_model,
                self.model,
                self.order_fk_field,
                order_id,
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(
                "Operation violates a database uniqueness or foreign-key constraint."
            ) from exc
        except SQLAlchemyError as exc:
            db.rollback()
            raise DatabaseAppError("Database operation failed.") from exc

    def create(self, db: Session, payload: CreateT) -> ItemT:
        data = payload.model_dump()
        order_id = data[self.order_fk_field]
        self._ensure_order_items_mutable(db, order_id)
        product = ensure_exists(db, ProductModel, data["product_id"], "Product")

        unit_amount = data.get(self.unit_amount_field)
        if unit_amount is None:
            if not self.allow_product_price_default:
                raise ValidationAppError(f"{self.unit_amount_field} is required.")
            unit_amount = product.price

        quantity = data["quantity"]
        self._validate_qty_and_amount(quantity, Decimal(unit_amount))

        quantized_unit = quantize_money(Decimal(unit_amount))
        data[self.unit_amount_field] = quantized_unit
        data["subtotal"] = quantize_money(Decimal(quantity) * quantized_unit)

        instance = self.model(**data)
        db.add(instance)
        self._flush_recalculate_and_commit(db, order_id)
        db.refresh(instance)
        return instance

    def update(self, db: Session, record_id: int, payload: UpdateT) -> ItemT:
        instance = self.get_by_id(db, record_id)
        order_id = getattr(instance, self.order_fk_field)
        self._ensure_order_items_mutable(db, order_id)
        updates = payload.model_dump(exclude_unset=True)

        if "product_id" in updates:
            ensure_exists(db, ProductModel, updates["product_id"], "Product")

        new_quantity = updates.get("quantity", instance.quantity)
        new_unit_amount = updates.get(
            self.unit_amount_field, getattr(instance, self.unit_amount_field)
        )
        self._validate_qty_and_amount(new_quantity, Decimal(new_unit_amount))

        quantized_unit = quantize_money(Decimal(new_unit_amount))
        if self.unit_amount_field in updates:
            updates[self.unit_amount_field] = quantized_unit
        updates["subtotal"] = quantize_money(Decimal(new_quantity) * quantized_unit)

        for field, value in updates.items():
            setattr(instance, field, value)

        self._flush_recalculate_and_commit(db, order_id)
        db.refresh(instance)
        return instance

    def delete(self, db: Session, record_id: int) -> None:
        instance = self.get_by_id(db, record_id)
        order_id = getattr(instance, self.order_fk_field)
        self._ensure_order_items_mutable(db, order_id)
        db.delete(instance)
        self._flush_recalculate_and_commit(db, order_id)
