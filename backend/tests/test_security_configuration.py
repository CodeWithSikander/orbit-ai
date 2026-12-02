"""Focused tests for safe runtime configuration and error handling."""

import os
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import (
    get_secret_key,
    resolve_access_token_expiry,
    resolve_cors_origins,
    resolve_jwt_algorithm,
)
from app.core.exceptions import ConfigurationAppError, DatabaseAppError
from app.main import app
from app.services.base_service import commit_session
from app.services.sales_order_item_service import SalesOrderItemService


class SecurityConfigurationTests(unittest.TestCase):
    def test_jwt_algorithm_is_limited_to_hmac_algorithms(self) -> None:
        self.assertEqual(resolve_jwt_algorithm("hs256"), "HS256")
        for value in ("none", "RS256", ""):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "JWT_ALGORITHM"):
                    resolve_jwt_algorithm(value)

    def test_access_token_expiry_must_be_a_bounded_positive_integer(self) -> None:
        self.assertEqual(resolve_access_token_expiry("60"), 60)
        for value in ("", "abc", "0", "-1", "1441"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "ACCESS_TOKEN_EXPIRE_MINUTES"):
                    resolve_access_token_expiry(value)

    def test_cors_origins_require_an_explicit_http_origin_allowlist(self) -> None:
        self.assertEqual(
            resolve_cors_origins("http://localhost:5174,https://orbit.example"),
            ("http://localhost:5174", "https://orbit.example"),
        )
        for value in (
            "*",
            "",
            "http://*.example.test",
            "http://example.test/path",
            "http://example.test:invalid",
            "file://example.test",
        ):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "CORS_ORIGINS"):
                    resolve_cors_origins(value)

    def test_secret_key_must_be_configured_and_at_least_32_characters(self) -> None:
        with patch.dict(os.environ, {"SECRET_KEY": "x" * 31}):
            with self.assertRaises(ConfigurationAppError) as raised:
                get_secret_key()
            self.assertEqual(raised.exception.status_code, 503)
            self.assertNotIn("x" * 31, raised.exception.detail)

        with patch.dict(os.environ, {"SECRET_KEY": "x" * 32}):
            self.assertEqual(len(get_secret_key()), 32)

        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConfigurationAppError) as raised:
                get_secret_key()
            self.assertEqual(raised.exception.status_code, 503)
            self.assertIn("SECRET_KEY", raised.exception.detail)

    def test_database_errors_do_not_return_driver_details(self) -> None:
        marker = "sensitive SQL and connection details"
        session = Mock()
        session.commit.side_effect = SQLAlchemyError(marker)

        with self.assertRaises(DatabaseAppError) as raised:
            commit_session(session)

        self.assertEqual(raised.exception.detail, "Database operation failed.")
        self.assertNotIn(marker, raised.exception.detail)
        session.rollback.assert_called_once()

    def test_order_item_database_errors_do_not_return_driver_details(self) -> None:
        marker = "sensitive SQL and connection details"
        session = Mock()
        session.commit.side_effect = SQLAlchemyError(marker)

        with patch("app.services.order_base_service.recalculate_order_total"):
            with self.assertRaises(DatabaseAppError) as raised:
                SalesOrderItemService()._flush_recalculate_and_commit(session, 1)

        self.assertEqual(raised.exception.detail, "Database operation failed.")
        self.assertNotIn(marker, raised.exception.detail)
        session.rollback.assert_called_once()

    def test_cors_is_restricted_and_csv_download_header_is_exposed(self) -> None:
        with TestClient(app) as client:
            preflight = client.options(
                "/health",
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            self.assertEqual(preflight.status_code, 200)
            self.assertNotIn("*", preflight.headers["access-control-allow-methods"])
            self.assertIn(
                "authorization",
                preflight.headers["access-control-allow-headers"].lower(),
            )

            response = client.get(
                "/health",
                headers={"Origin": "http://localhost:5173"},
            )
            self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:5173")
            self.assertEqual(
                response.headers["access-control-expose-headers"],
                "Content-Disposition",
            )

            disallowed = client.get(
                "/health",
                headers={"Origin": "https://untrusted.example"},
            )
            self.assertNotIn("access-control-allow-origin", disallowed.headers)


if __name__ == "__main__":
    unittest.main()
