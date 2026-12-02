"""ORM model representing an employee in ORBIT AI."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base_model import Base, TimestampMixin


class EmployeeModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``employees`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin``.
    - Encapsulation: stores employee profile, role placement, compensation,
      and active employment status cleanly within a dedicated ORM entity.
    """

    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the employee.",
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Employee's full legal or display name.",
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique, indexed corporate email address for the employee.",
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Optional contact phone number.",
    )

    department: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Optional department name (e.g., 'Operations', 'Sales', 'Procurement').",
    )

    position: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Optional job title or position.",
    )

    salary: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
        comment="Optional salary amount with 2 decimal places.",
    )

    hire_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        comment="Optional employment start date.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the employee is currently active.",
    )

    __table_args__ = (
        CheckConstraint("salary >= 0", name="ck_employees_salary_nonnegative"),
        Index("ix_employees_department_is_active", "department", "is_active"),
    )

    def __repr__(self) -> str:
        return (
            f"EmployeeModel(id={self.id!r}, full_name={self.full_name!r}, "
            f"email={self.email!r}, department={self.department!r}, "
            f"position={self.position!r}, is_active={self.is_active!r})"
        )
