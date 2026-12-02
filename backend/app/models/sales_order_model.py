"""ORM model representing a customer sales order in ORBIT AI."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import Base, TimestampMixin


class SalesOrderModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``sales_orders`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Aggregation: ``customer_id`` FK associates each sales order with a
      ``CustomerModel`` without owning the customer's lifecycle.
    """

    __tablename__ = "sales_orders"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the sales order.",
    )

    customer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FK to customers.id identifying the ordering customer.",
    )

    order_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique human-readable sales order reference number.",
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
        comment="Total order monetary value with 2 decimal places.",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
        comment="Order lifecycle status (e.g., 'pending', 'confirmed', 'shipped', 'cancelled').",
    )

    order_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timezone-aware timestamp when the order was placed.",
    )

    customer = relationship(
        "CustomerModel",
        back_populates=None,
        lazy="select",
    )

    __table_args__ = (
        Index("ix_sales_orders_customer_status", "customer_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"SalesOrderModel(id={self.id!r}, order_number={self.order_number!r}, "
            f"customer_id={self.customer_id!r}, total_amount={self.total_amount!r}, "
            f"status={self.status!r})"
        )
