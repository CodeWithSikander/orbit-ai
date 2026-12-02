"""Focused API tests for public registration role assignment."""

import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.db.database import Base
from app.main import app as fastapi_app


class AuthRegistrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "test-only-secret-for-auth-registration"

        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
        )

        self.previous_dependency_overrides = fastapi_app.dependency_overrides.copy()

        def override_get_db():
            with session_factory() as db:
                yield db

        fastapi_app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(fastapi_app)

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_dependency_overrides)
        self.engine.dispose()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    def register(self, email: str, **extra_fields: str):
        payload = {
            "full_name": "Test User",
            "email": email,
            "password": "valid-password-123",
            **extra_fields,
        }
        return self.client.post("/api/v1/auth/register", json=payload)

    def test_registration_creates_employee_by_default(self) -> None:
        response = self.register("employee@example.com")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "employee")

    def test_admin_role_in_registration_request_is_ignored(self) -> None:
        response = self.register("admin-attempt@example.com", role="admin")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "employee")

    def test_manager_role_in_registration_request_is_ignored(self) -> None:
        response = self.register("manager-attempt@example.com", role="manager")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "employee")

    def test_registered_employee_can_log_in(self) -> None:
        registration = self.register("login@example.com")
        self.assertEqual(registration.status_code, 201)

        response = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "login@example.com",
                "password": "valid-password-123",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["access_token"])
        self.assertEqual(response.json()["user"]["role"], "employee")


if __name__ == "__main__":
    unittest.main()
