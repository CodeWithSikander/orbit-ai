"""ORM model representing a product in ORBIT AI."""

from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base_model import Base, TimestampMixin


class ProductModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``products`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Encapsulation: ``price`` uses ``Numeric(12, 2)`` to prevent floating-point
      rounding errors in financial data.
    """

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the product.",
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Human-readable product name.",
    )

    sku: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Stock Keeping Unit — unique product code used in inventory.",
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Optional detailed description of the product.",
    )

    price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Unit price with up to 12 digits total and 2 decimal places.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the product is currently available for sale.",
    )

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_products_price_nonnegative"),
        # Composite index to quickly filter active products by name prefix lookups.
        Index("ix_products_name_is_active", "name", "is_active"),
    )

    def __repr__(self) -> str:
        return (
            f"ProductModel(id={self.id!r}, sku={self.sku!r}, "
            f"name={self.name!r}, price={self.price!r}, is_active={self.is_active!r})"
        )
