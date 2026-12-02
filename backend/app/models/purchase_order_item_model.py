"""ORM model representing line items within a purchase order in ORBIT AI."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import Base, TimestampMixin


class PurchaseOrderItemModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``purchase_order_items`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Composition & Aggregation: line items belong to a ``PurchaseOrderModel``
      and reference a ``ProductModel``; both associations restrict deletion of
      their referenced records while the line item exists.
    """

    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the purchase order line item.",
    )

    purchase_order_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("purchase_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to purchase_orders.id identifying the parent purchase order.",
    )

    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to products.id identifying the procured product.",
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Number of units ordered from the supplier.",
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Unit procurement cost captured at order creation.",
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Line item subtotal (quantity * unit_cost).",
    )

    purchase_order = relationship(
        "PurchaseOrderModel",
        back_populates=None,
        lazy="select",
    )

    product = relationship(
        "ProductModel",
        back_populates=None,
        lazy="select",
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_purchase_order_items_quantity_positive"),
        CheckConstraint("unit_cost >= 0", name="ck_purchase_order_items_unit_cost_nonnegative"),
        CheckConstraint("subtotal >= 0", name="ck_purchase_order_items_subtotal_nonnegative"),
        Index(
            "ix_purchase_order_items_order_product",
            "purchase_order_id",
            "product_id",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"PurchaseOrderItemModel(id={self.id!r}, purchase_order_id={self.purchase_order_id!r}, "
            f"product_id={self.product_id!r}, quantity={self.quantity!r}, "
            f"unit_cost={self.unit_cost!r}, subtotal={self.subtotal!r})"
        )
