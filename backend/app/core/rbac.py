"""Role-based access control (RBAC) constants and FastAPI dependencies."""

from collections.abc import Callable

from fastapi import Depends

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError
from app.models.user_model import UserModel

ROLE_ADMIN = "admin"
ROLE_MANAGER = "manager"
ROLE_EMPLOYEE = "employee"

ALL_ROLES: tuple[str, ...] = (ROLE_ADMIN, ROLE_MANAGER, ROLE_EMPLOYEE)
OPERATIONS_ROLES: tuple[str, ...] = (ROLE_ADMIN, ROLE_MANAGER)
ADMIN_ONLY_ROLES: tuple[str, ...] = (ROLE_ADMIN,)


def require_roles(*allowed_roles: str) -> Callable[[UserModel], UserModel]:
    """Return a dependency ensuring the authenticated user holds an allowed role."""
    normalized_allowed = {role.lower() for role in allowed_roles}

    def _role_checker(
        current_user: UserModel = Depends(get_current_user),
    ) -> UserModel:
        if current_user.role.lower() not in normalized_allowed:
            raise ForbiddenError(
                f"Role '{current_user.role}' is not authorized to perform this action."
            )
        return current_user

    return _role_checker
