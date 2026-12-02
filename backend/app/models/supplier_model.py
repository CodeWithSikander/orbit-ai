"""ORM model representing a supplier in ORBIT AI."""

from sqlalchemy import Boolean, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base_model import Base, TimestampMixin


class SupplierModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``suppliers`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Encapsulation: stores vendor company details, contact information, and
      active status within a dedicated ORM entity.
    """

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the supplier.",
    )

    company_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Official supplier company name.",
    )

    contact_person: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
        comment="Optional primary point of contact at the supplier.",
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
        index=True,
        comment="Optional unique email address for supplier communications.",
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Optional contact phone number.",
    )

    address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Optional supplier headquarters or warehouse address.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the supplier is currently active for procurement.",
    )

    __table_args__ = (
        Index("ix_suppliers_company_name_is_active", "company_name", "is_active"),
    )

    def __repr__(self) -> str:
        return (
            f"SupplierModel(id={self.id!r}, company_name={self.company_name!r}, "
            f"email={self.email!r}, is_active={self.is_active!r})"
        )
