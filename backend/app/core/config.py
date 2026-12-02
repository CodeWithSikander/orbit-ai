"""Application settings loaded from environment variables."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.core.exceptions import ConfigurationAppError

# Load `.env` from project root or backend directory if present (never overrides existing env vars).
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_BACKEND_DIR = _PROJECT_ROOT / "backend"
load_dotenv(_PROJECT_ROOT / ".env", override=False)
load_dotenv(_BACKEND_DIR / ".env", override=False)

_ALLOWED_JWT_ALGORITHMS = frozenset({"HS256", "HS384", "HS512"})
_MIN_SECRET_KEY_LENGTH = 32
_MAX_ACCESS_TOKEN_EXPIRE_MINUTES = 1440


def resolve_database_url(value: str | None = None) -> str:
    """Resolve and validate the configured database URL without connecting."""
    if value is None:
        default_path = (_BACKEND_DIR / "orbit_ai.db").resolve()
        return f"sqlite:///{default_path.as_posix()}"

    configured_url = value.strip()
    if not configured_url:
        raise RuntimeError("DATABASE_URL is set but empty.")

    try:
        url = make_url(configured_url)
    except (ArgumentError, TypeError, ValueError):
        raise RuntimeError(
            "DATABASE_URL is invalid. Configure a valid SQLite or PostgreSQL URL."
        ) from None

    backend = url.get_backend_name()
    if backend not in {"sqlite", "postgresql"}:
        raise RuntimeError(
            "DATABASE_URL uses an unsupported database backend. "
            "Supported backends are SQLite and PostgreSQL."
        )

    if backend == "sqlite" and url.database not in (None, "", ":memory:"):
        if "\x00" in url.database:
            raise RuntimeError("DATABASE_URL contains an invalid SQLite path.")
        database_path = Path(url.database).expanduser()
        if not database_path.is_absolute():
            database_path = _PROJECT_ROOT / database_path
        url = url.set(database=database_path.resolve().as_posix())

    return url.render_as_string(hide_password=False)


def resolve_database_url_for_environment(
    value: str | None = None,
    environment: str | None = None,
) -> str:
    """Require PostgreSQL for production while preserving local SQLite defaults."""
    app_environment = (
        environment
        if environment is not None
        else os.environ.get("APP_ENV", "development")
    ).strip().lower()
    if app_environment not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must be development, test, or production.")
    if app_environment != "production":
        return resolve_database_url(value)
    if value is None or not value.strip():
        raise RuntimeError("DATABASE_URL must be configured for production.")

    resolved_url = resolve_database_url(value)
    if make_url(resolved_url).get_backend_name() != "postgresql":
        raise RuntimeError("Production DATABASE_URL must use PostgreSQL.")
    return resolved_url


def resolve_jwt_algorithm(value: str | None = None) -> str:
    """Return a supported HMAC algorithm or fail without echoing input."""
    algorithm = (value if value is not None else os.environ.get("JWT_ALGORITHM", "HS256"))
    algorithm = algorithm.strip().upper()
    if algorithm not in _ALLOWED_JWT_ALGORITHMS:
        raise RuntimeError("JWT_ALGORITHM must be HS256, HS384, or HS512.")
    return algorithm


def resolve_access_token_expiry(value: str | None = None) -> int:
    """Return a bounded access-token lifetime in minutes."""
    configured_value = (
        value
        if value is not None
        else os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    )
    try:
        expiry_minutes = int(configured_value)
    except (TypeError, ValueError):
        raise RuntimeError(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be an integer between 1 and 1440."
        ) from None
    if not 1 <= expiry_minutes <= _MAX_ACCESS_TOKEN_EXPIRE_MINUTES:
        raise RuntimeError(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be an integer between 1 and 1440."
        )
    return expiry_minutes


def resolve_cors_origins(value: str | None = None) -> tuple[str, ...]:
    """Return explicit HTTP(S) origins, rejecting wildcards and malformed entries."""
    configured_value = (
        value if value is not None else os.environ.get("CORS_ORIGINS")
    )
    if configured_value is None:
        return ("http://localhost:5173", "http://127.0.0.1:5173")

    origins = tuple(origin.strip().rstrip("/") for origin in configured_value.split(","))
    if not origins or any(not origin or origin == "*" for origin in origins):
        raise RuntimeError(
            "CORS_ORIGINS must be a comma-separated list of explicit HTTP(S) origins."
        )
    for origin in origins:
        try:
            parsed = urlsplit(origin)
            parsed.port
        except ValueError:
            raise RuntimeError("CORS_ORIGINS must contain valid HTTP(S) origins.") from None
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or "*" in parsed.netloc
            or not parsed.hostname
            or parsed.path
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise RuntimeError(
                "CORS_ORIGINS must contain explicit HTTP(S) origins without wildcards, "
                "paths, or credentials."
            )
    return origins


APP_ENV: str = os.environ.get("APP_ENV", "development").strip().lower()
DATABASE_URL: str = resolve_database_url_for_environment(
    os.environ.get("DATABASE_URL"),
    APP_ENV,
)

JWT_ALGORITHM: str = resolve_jwt_algorithm()
ACCESS_TOKEN_EXPIRE_MINUTES: int = resolve_access_token_expiry()
CORS_ORIGINS: tuple[str, ...] = resolve_cors_origins()
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()


def get_secret_key() -> str:
    """Return the JWT signing secret from the environment or fail explicitly."""
    secret = os.environ.get("SECRET_KEY", "").strip()
    if not secret:
        raise ConfigurationAppError(
            "SECRET_KEY environment variable is not set. "
            "Configure it before issuing or verifying JWT tokens."
        )
    if len(secret) < _MIN_SECRET_KEY_LENGTH:
        raise ConfigurationAppError("SECRET_KEY must be at least 32 characters long.")
    return secret
