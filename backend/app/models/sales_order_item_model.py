"""ORM model representing line items within a sales order in ORBIT AI."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import Base, TimestampMixin


class SalesOrderItemModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``sales_order_items`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Composition & Aggregation: line items belong to a ``SalesOrderModel``
      and reference a ``ProductModel``; both associations restrict deletion of
      their referenced records while the line item exists.
    """

    __tablename__ = "sales_order_items"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the sales order line item.",
    )

    sales_order_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("sales_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to sales_orders.id identifying the parent sales order.",
    )

    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to products.id identifying the ordered product.",
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Number of units ordered for this line item.",
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Unit price captured at the time of the order.",
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Line item subtotal (quantity * unit_price).",
    )

    sales_order = relationship(
        "SalesOrderModel",
        back_populates=None,
        lazy="select",
    )

    product = relationship(
        "ProductModel",
        back_populates=None,
        lazy="select",
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sales_order_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_sales_order_items_unit_price_nonnegative"),
        CheckConstraint("subtotal >= 0", name="ck_sales_order_items_subtotal_nonnegative"),
        Index(
            "ix_sales_order_items_order_product",
            "sales_order_id",
            "product_id",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"SalesOrderItemModel(id={self.id!r}, sales_order_id={self.sales_order_id!r}, "
            f"product_id={self.product_id!r}, quantity={self.quantity!r}, "
            f"unit_price={self.unit_price!r}, subtotal={self.subtotal!r})"
        )
