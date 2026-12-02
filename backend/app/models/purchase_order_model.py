"""ORM model representing a supplier purchase order in ORBIT AI."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import Base, TimestampMixin


class PurchaseOrderModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``purchase_orders`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Aggregation: ``supplier_id`` FK associates each purchase order with a
      ``SupplierModel`` without owning the supplier's lifecycle.
    """

    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the purchase order.",
    )

    supplier_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to suppliers.id identifying the vendor for this purchase order.",
    )

    order_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique human-readable purchase order reference number.",
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
        comment="Total purchase order monetary value with 2 decimal places.",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
        comment="Purchase order lifecycle status (e.g., 'pending', 'approved', 'received', 'cancelled').",
    )

    order_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timezone-aware timestamp when the purchase order was created.",
    )

    supplier = relationship(
        "SupplierModel",
        back_populates=None,
        lazy="select",
    )

    __table_args__ = (
        Index("ix_purchase_orders_supplier_status", "supplier_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"PurchaseOrderModel(id={self.id!r}, order_number={self.order_number!r}, "
            f"supplier_id={self.supplier_id!r}, total_amount={self.total_amount!r}, "
            f"status={self.status!r})"
        )
