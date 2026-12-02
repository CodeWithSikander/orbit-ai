"""ORM model representing a customer in ORBIT AI."""

from sqlalchemy import Boolean, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base_model import Base, TimestampMixin


class CustomerModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``customers`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Encapsulation: stores customer contact and activation state cleanly within
      a dedicated ORM entity.
    """

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the customer.",
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Customer's full name or primary contact name.",
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
        index=True,
        comment="Optional unique, indexed email address for the customer.",
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Optional contact phone number.",
    )

    address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Optional billing or shipping address.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the customer record is currently active.",
    )

    __table_args__ = (
        Index("ix_customers_full_name_is_active", "full_name", "is_active"),
    )

    def __repr__(self) -> str:
        return (
            f"CustomerModel(id={self.id!r}, full_name={self.full_name!r}, "
            f"email={self.email!r}, is_active={self.is_active!r})"
        )
