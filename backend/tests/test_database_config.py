"""Tests for database URL resolution and driver configuration."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

from sqlalchemy.engine import make_url

from app.core.config import (
    _BACKEND_DIR,
    resolve_database_url,
    resolve_database_url_for_environment,
)


class DatabaseConfigTests(unittest.TestCase):
    def test_default_url_points_to_absolute_backend_database(self) -> None:
        url = make_url(resolve_database_url())

        self.assertEqual(url.get_backend_name(), "sqlite")
        self.assertEqual(url.database, (_BACKEND_DIR / "orbit_ai.db").resolve().as_posix())
        self.assertTrue(Path(url.database).is_absolute())

    def test_relative_sqlite_path_is_independent_of_current_directory(self) -> None:
        original_cwd = Path.cwd()
        try:
            os.chdir(Path.home())
            url_from_home = resolve_database_url("sqlite:///./backend/local.db")
            os.chdir(_BACKEND_DIR)
            url_from_backend = resolve_database_url("sqlite:///./backend/local.db")
        finally:
            os.chdir(original_cwd)

        self.assertEqual(url_from_home, url_from_backend)
        self.assertEqual(
            make_url(url_from_home).database,
            (_BACKEND_DIR.parent / "backend" / "local.db").resolve().as_posix(),
        )

    def test_explicit_windows_sqlite_path_is_preserved(self) -> None:
        url = make_url(
            resolve_database_url("sqlite:///C:/Orbit/Database/orbit_ai.db")
        )

        self.assertEqual(url.get_backend_name(), "sqlite")
        self.assertEqual(url.database, "C:/Orbit/Database/orbit_ai.db")

    def test_valid_postgresql_url_parses_without_connecting(self) -> None:
        url = make_url(
            resolve_database_url(
                "postgresql+psycopg2://sample:placeholder@db.example.invalid:5432/orbit_ai"
            )
        )

        self.assertEqual(url.get_backend_name(), "postgresql")
        self.assertEqual(url.drivername, "postgresql+psycopg2")
        self.assertEqual(url.host, "db.example.invalid")
        self.assertEqual(url.database, "orbit_ai")

    def test_production_requires_an_explicit_database_url(self) -> None:
        with self.assertRaisesRegex(
            RuntimeError,
            "DATABASE_URL must be configured for production",
        ):
            resolve_database_url_for_environment(None, "production")

    def test_production_rejects_sqlite(self) -> None:
        with self.assertRaisesRegex(
            RuntimeError,
            "Production DATABASE_URL must use PostgreSQL",
        ):
            resolve_database_url_for_environment(
                "sqlite:///./backend/orbit_ai_dev.db",
                "production",
            )

    def test_production_accepts_postgresql_without_connecting(self) -> None:
        url = resolve_database_url_for_environment(
            "postgresql+psycopg2://sample:placeholder@db.example.invalid:5432/orbit_ai",
            "production",
        )

        self.assertEqual(make_url(url).get_backend_name(), "postgresql")

    def test_empty_malformed_and_unsupported_urls_fail_clearly(self) -> None:
        cases = (
            ("", "DATABASE_URL is set but empty"),
            ("://", "DATABASE_URL is invalid"),
            ("mysql://localhost/orbit_ai", "unsupported database backend"),
        )
        for value, expected_message in cases:
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, expected_message):
                    resolve_database_url(value)

    def test_unknown_application_environment_is_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "APP_ENV must be"):
            resolve_database_url_for_environment(
                "sqlite:///./backend/orbit_ai_dev.db",
                "prod",
            )

    def test_missing_database_driver_fails_without_fallback_or_credential_leak(self) -> None:
        credential_marker = "test-credential-must-not-appear"
        environment = os.environ.copy()
        environment["DATABASE_URL"] = (
            "postgresql+driver_that_does_not_exist://user:"
            f"{credential_marker}@localhost/orbit_ai"
        )
        backend_dir = Path(__file__).resolve().parents[1]
        script = """
try:
    import app.db.database
except RuntimeError as exc:
    assert str(exc) == (
        "Unable to load the database driver configured by DATABASE_URL."
    )
else:
    raise AssertionError("Missing database driver unexpectedly loaded")
"""

        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=backend_dir,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(credential_marker, result.stdout)
        self.assertNotIn(credential_marker, result.stderr)


if __name__ == "__main__":
    unittest.main()
