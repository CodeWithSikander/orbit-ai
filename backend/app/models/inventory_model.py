"""ORM model representing inventory stock levels in ORBIT AI."""

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import Base, TimestampMixin


class InventoryModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``inventory`` table.

    Tracks the current stock level of a single product at a warehouse location.
    One inventory record maps to exactly one product (1-to-1 via unique FK).

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Aggregation: ``product_id`` FK associates this record with a ``ProductModel``
      without owning its lifecycle.
    """

    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the inventory record.",
    )

    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
        comment="FK to products.id. Unique: one inventory record per product.",
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Current stock quantity on hand.",
    )

    reorder_level: Mapped[int] = mapped_column(
        Integer,
        default=10,
        nullable=False,
        comment="Stock threshold below which a reorder should be triggered.",
    )

    warehouse_location: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Optional physical or logical location within the warehouse.",
    )

    # Relationship back to ProductModel (lazy loaded by default).
    product = relationship(
        "ProductModel",
        back_populates=None,
        lazy="select",
    )

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonnegative"),
        CheckConstraint("reorder_level >= 0", name="ck_inventory_reorder_level_nonnegative"),
        # Composite index to quickly find low-stock items in a given location.
        Index("ix_inventory_location_quantity", "warehouse_location", "quantity"),
    )

    def __repr__(self) -> str:
        return (
            f"InventoryModel(id={self.id!r}, product_id={self.product_id!r}, "
            f"quantity={self.quantity!r}, reorder_level={self.reorder_level!r}, "
            f"warehouse_location={self.warehouse_location!r})"
        )
