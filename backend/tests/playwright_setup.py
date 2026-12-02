"""Initialize a disposable SQLite database and admin for Playwright E2E tests."""

import os
from pathlib import Path
import sys
import tempfile

BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIRECTORY))

from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import resolve_database_url
from app.db.engine import create_engine_for_url
from app.models import Base
from app.schemas.auth_schema import UserRegister
from app.services.auth_service import auth_service


def main() -> None:
    configured_database_url = os.environ.get("DATABASE_URL")
    expected_database_url = os.environ.get("ORBIT_E2E_DATABASE_URL")
    temporary_directory = os.environ.get("ORBIT_E2E_RUN_DIRECTORY")
    if not configured_database_url or not expected_database_url or not temporary_directory:
        raise RuntimeError("The isolated E2E database target was not fully configured.")

    database_url = resolve_database_url(configured_database_url)
    if database_url != resolve_database_url(expected_database_url):
        raise RuntimeError("Refusing an E2E database URL that differs from its test target.")

    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise RuntimeError("E2E setup requires an isolated SQLite database file.")

    database_path = Path(url.database).resolve()
    temporary_root = Path(tempfile.gettempdir()).resolve()
    expected_directory = Path(temporary_directory).resolve()
    expected_database_path = expected_directory / "e2e.sqlite"
    if (
        expected_directory.parent != temporary_root
        or not expected_directory.name.startswith("orbit-ai-playwright-")
        or database_path != expected_database_path
    ):
        raise RuntimeError("Refusing an E2E database outside its verified temporary target.")

    protected_databases = {
        BACKEND_DIRECTORY / "orbit_ai.db",
        BACKEND_DIRECTORY / "orbit_ai_demo.db",
    }
    if database_path in {path.resolve() for path in protected_databases}:
        raise RuntimeError("Refusing to use a protected application database for E2E.")
    if database_path.exists():
        raise RuntimeError("Refusing to initialize an existing E2E database.")

    admin_email = os.environ.get("ORBIT_E2E_ADMIN_EMAIL", "")
    admin_password = os.environ.get("ORBIT_E2E_ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        raise RuntimeError("E2E administrator credentials were not provided.")

    engine = create_engine_for_url(database_url)
    try:
        Base.metadata.create_all(bind=engine)
        with sessionmaker(bind=engine, expire_on_commit=False)() as db:
            payload = UserRegister.model_validate(
                {
                    "full_name": "Playwright Test Administrator",
                    "email": admin_email,
                    "password": admin_password,
                }
            )
            auth_service.create_initial_admin(db, payload)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
