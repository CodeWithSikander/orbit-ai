"""ORM model representing a system user in ORBIT AI."""

from sqlalchemy import Boolean, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base_model import Base, TimestampMixin


class UserModel(Base, TimestampMixin):
    """
    SQLAlchemy ORM model for the ``users`` table.

    OOP Concepts:
    - Inheritance: inherits table metadata from ``Base`` and audit timestamps
      from ``TimestampMixin`` without duplicating column definitions.
    - Encapsulation: ``hashed_password`` stores only a bcrypt/argon2 hash;
      plain-text passwords are never persisted.

    Roles map to the domain classes in ``app/domain/roles.py``:
    ``"admin"``, ``"manager"``, or ``"employee"``.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        comment="Unique integer identifier for the user.",
    )

    full_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="User's full display name.",
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique, indexed email address used as the login identifier.",
    )

    # Security: only the hashed form of the password is ever stored.
    # Hashing is performed in the service/auth layer before this model is populated.
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Bcrypt/Argon2 hash of the user's password. Never plain-text.",
    )

    role: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="User role: 'admin', 'manager', or 'employee'.",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the user account is currently active.",
    )

    # Composite index for common access patterns:
    # filtering active users of a specific role (e.g. RBAC lookups).
    __table_args__ = (
        Index("ix_users_role_is_active", "role", "is_active"),
    )

    def __repr__(self) -> str:
        return (
            f"UserModel(id={self.id!r}, email={self.email!r}, "
            f"role={self.role!r}, is_active={self.is_active!r})"
        )
