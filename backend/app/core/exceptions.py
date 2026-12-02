"""Domain and application exceptions mapped cleanly to HTTP responses."""


class AppError(Exception):
    """Base application exception carrying an HTTP status code and detail message."""

    status_code: int = 400

    def __init__(self, detail: str, status_code: int | None = None) -> None:
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail)


class NotFoundError(AppError):
    """Raised when a requested record or foreign-key target does not exist."""

    status_code = 404


class UnauthorizedError(AppError):
    """Raised when authentication credentials or JWT tokens are missing or invalid."""

    status_code = 401


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission for an action."""

    status_code = 403


class ConflictError(AppError):
    """Raised on uniqueness violations or relationship-breaking deletes."""

    status_code = 409


class ValidationAppError(AppError):
    """Raised when business-rule validation fails."""

    status_code = 422


class ConfigurationAppError(AppError):
    """Raised when required runtime configuration is unavailable or invalid."""

    status_code = 503


class DatabaseAppError(AppError):
    """Raised on unexpected SQLAlchemy persistence failures."""

    status_code = 500
