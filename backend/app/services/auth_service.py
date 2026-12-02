"""Authentication service handling user registration, login, and token issuance."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.rbac import ROLE_ADMIN, ROLE_EMPLOYEE
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user_model import UserModel
from app.schemas.auth_schema import UserLogin, UserRegister
from app.services.base_service import commit_session, ensure_unique_field


class AuthService:
    """Service encapsulating registration and password/JWT authentication."""

    def register(self, db: Session, payload: UserRegister) -> UserModel:
        """Create a new user with an Argon2-hashed password."""
        return self._create_user(db, payload, ROLE_EMPLOYEE)

    def has_administrator(self, db: Session) -> bool:
        """Return whether any administrator account already exists."""
        return (
            db.execute(
                select(UserModel.id)
                .where(UserModel.role == ROLE_ADMIN)
                .limit(1)
            ).scalar_one_or_none()
            is not None
        )

    def create_initial_admin(self, db: Session, payload: UserRegister) -> UserModel:
        """Create the initial administrator through a trusted local setup flow."""
        if self.has_administrator(db):
            raise ConflictError("An administrator already exists.")
        return self._create_user(db, payload, ROLE_ADMIN)

    def _create_user(
        self, db: Session, payload: UserRegister, role: str
    ) -> UserModel:
        ensure_unique_field(db, UserModel, "email", payload.email, "User")
        user = UserModel(
            full_name=payload.full_name,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            role=role,
            is_active=True,
        )
        db.add(user)
        commit_session(db)
        db.refresh(user)
        return user

    def login(self, db: Session, payload: UserLogin) -> dict[str, Any]:
        """Verify user credentials and issue a signed JWT access token."""
        user = db.execute(
            select(UserModel).where(UserModel.email == payload.email)
        ).scalar_one_or_none()
        if user is None or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password.")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive.")

        token = create_access_token(subject=user.id, role=user.role)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user,
        }


auth_service = AuthService()
