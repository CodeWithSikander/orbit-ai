"""Tests for safe initial-admin provisioning and isolated demo seeding."""

from contextlib import redirect_stderr
from decimal import Decimal
import io
import os
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import sessionmaker

from app.api.assistant import get_assistant_provider
from app.api.deps import get_db
from app.cli import (
    SetupCommandError,
    main,
    provision_initial_admin,
    resolve_admin_database_url,
)
from app.core.exceptions import ConflictError
from app.core.security import verify_password
from app.db.engine import create_engine_for_url
from app.demo_seed import DemoSeedError, seed_demo_database
from app.main import app as fastapi_app
from app.models import (
    CustomerModel,
    InventoryModel,
    ProductModel,
    PurchaseOrderItemModel,
    PurchaseOrderModel,
    SalesOrderItemModel,
    SalesOrderModel,
    SupplierModel,
    UserModel,
)
from app.agents.gemini_provider import ProviderTurn


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


class InitialAdminProvisioningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "admin.db"
        self.engine = create_engine_for_url(sqlite_url(self.database_path))
        from app.models import Base

        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def tearDown(self) -> None:
        self.engine.dispose()
        self.temporary_directory.cleanup()

    def test_creates_first_admin_with_existing_hashing_and_registration_rules(self) -> None:
        password = "Local-demo-admin-password-28!"
        with self.session_factory() as db:
            admin = provision_initial_admin(
                db,
                full_name="Demo Administrator",
                email="admin@example.test",
                password=password,
            )
            self.assertEqual(admin.role, "admin")
            self.assertNotEqual(admin.hashed_password, password)
            self.assertTrue(verify_password(password, admin.hashed_password))

    def test_refuses_a_second_initial_administrator(self) -> None:
        with self.session_factory() as db:
            provision_initial_admin(
                db,
                full_name="First Administrator",
                email="first@example.test",
                password="first-admin-password",
            )
            with self.assertRaisesRegex(ConflictError, "administrator already exists"):
                provision_initial_admin(
                    db,
                    full_name="Second Administrator",
                    email="second@example.test",
                    password="second-admin-password",
                )
            count = db.execute(
                select(func.count()).select_from(UserModel).where(UserModel.role == "admin")
            ).scalar_one()
            self.assertEqual(count, 1)

    def test_invalid_input_is_rejected_without_echoing_password(self) -> None:
        with self.session_factory() as db:
            marker = "do-not-print-this-password"
            with self.assertRaises(SetupCommandError) as bad_email:
                provision_initial_admin(
                    db,
                    full_name="Valid Administrator",
                    email="not-an-email",
                    password=marker,
                )
            with self.assertRaises(SetupCommandError) as short_password:
                provision_initial_admin(
                    db,
                    full_name="Valid Administrator",
                    email="valid@example.test",
                    password="short",
                )
        self.assertNotIn(marker, str(bad_email.exception))
        self.assertNotIn("short", str(short_password.exception))

    def test_database_target_errors_are_safe_and_do_not_create_a_database(self) -> None:
        missing_path = self.database_path.parent / "missing.db"
        marker = "database-password-must-not-be-printed"
        missing_url = f"sqlite:///{missing_path.as_posix()}?token={marker}"

        with self.assertRaises(SetupCommandError) as raised:
            resolve_admin_database_url(missing_url)
        self.assertNotIn(marker, str(raised.exception))
        self.assertFalse(missing_path.exists())

        with self.assertRaises(SetupCommandError):
            resolve_admin_database_url(None)

    def test_cli_requires_explicit_database_confirmation(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            exit_code = main(
                [
                    "create-admin",
                    "--database-url",
                    sqlite_url(self.database_path),
                ]
            )
        self.assertEqual(exit_code, 2)
        self.assertIn("--confirm-database-target", stderr.getvalue())


class DemoDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.configured_path = self.directory / "configured-business.db"
        self.demo_path = self.directory / "orbit-demo.db"
        self.configured_url = sqlite_url(self.configured_path)
        self.demo_url = sqlite_url(self.demo_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_seed_requires_explicit_opt_in_and_never_targets_configured_database(self) -> None:
        with self.assertRaisesRegex(DemoSeedError, "explicit"):
            seed_demo_database(
                self.demo_url,
                configured_database_url=self.configured_url,
                confirmed=False,
            )
        self.assertFalse(self.demo_path.exists())

        with self.assertRaisesRegex(DemoSeedError, "matches DATABASE_URL"):
            seed_demo_database(
                self.configured_url,
                configured_database_url=self.configured_url,
                confirmed=True,
            )
        self.assertFalse(self.configured_path.exists())

    def test_existing_database_is_refused_without_modifying_its_contents(self) -> None:
        existing_engine = create_engine_for_url(self.demo_url)
        with existing_engine.begin() as connection:
            connection.execute(text("CREATE TABLE preserve_me (value TEXT NOT NULL)"))
            connection.execute(text("INSERT INTO preserve_me VALUES ('keep-this-row')"))
        existing_engine.dispose()

        with self.assertRaisesRegex(DemoSeedError, "already exists"):
            seed_demo_database(
                self.demo_url,
                configured_database_url=self.configured_url,
                confirmed=True,
            )

        check_engine = create_engine_for_url(self.demo_url)
        with check_engine.connect() as connection:
            preserved = connection.execute(
                text("SELECT value FROM preserve_me")
            ).scalar_one()
        check_engine.dispose()
        self.assertEqual(preserved, "keep-this-row")

    def test_seed_creates_fictional_pending_and_cancelled_orders_without_stock_moves(self) -> None:
        created_path = seed_demo_database(
            self.demo_url,
            configured_database_url=self.configured_url,
            confirmed=True,
        )
        self.assertEqual(created_path, self.demo_path)

        engine = create_engine_for_url(self.demo_url)
        session_factory = sessionmaker(bind=engine)
        with session_factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(ProductModel)), 3)
            self.assertEqual(db.scalar(select(func.count()).select_from(CustomerModel)), 2)
            self.assertEqual(db.scalar(select(func.count()).select_from(SupplierModel)), 1)
            self.assertEqual(db.scalar(select(func.count()).select_from(InventoryModel)), 3)
            self.assertEqual(db.scalar(select(func.count()).select_from(SalesOrderModel)), 2)
            self.assertEqual(db.scalar(select(func.count()).select_from(PurchaseOrderModel)), 1)
            self.assertEqual(
                db.scalar(select(func.count()).select_from(SalesOrderItemModel)), 3
            )
            self.assertEqual(
                db.scalar(select(func.count()).select_from(PurchaseOrderItemModel)), 2
            )
            statuses = set(db.scalars(select(SalesOrderModel.status)).all())
            self.assertEqual(statuses, {"pending", "cancelled"})
            purchase_status = db.scalar(select(PurchaseOrderModel.status))
            self.assertEqual(purchase_status, "pending")
            quantities = db.scalars(select(InventoryModel.quantity).order_by(InventoryModel.id)).all()
            self.assertEqual(quantities, [20, 12, 45])
            totals = set(db.scalars(select(SalesOrderModel.total_amount)).all())
            self.assertEqual(totals, {Decimal("67.75"), Decimal("39.95")})
        engine.dispose()

    def test_repeated_seed_refuses_existing_demo_file(self) -> None:
        seed_demo_database(
            self.demo_url,
            configured_database_url=self.configured_url,
            confirmed=True,
        )
        with self.assertRaisesRegex(DemoSeedError, "already exists"):
            seed_demo_database(
                self.demo_url,
                configured_database_url=self.configured_url,
                confirmed=True,
            )


class _StaticAssistantProvider:
    def generate(
        self,
        *,
        system_instruction: str,
        contents: list[dict[str, object]],
        tools: list[dict[str, object]],
    ) -> ProviderTurn:
        if not system_instruction or not contents or not tools:
            raise AssertionError("The assistant did not receive its expected context.")
        return ProviderTurn(
            text="The demo assistant is responding.",
            function_calls=(),
            model_content={
                "role": "model",
                "parts": [{"text": "The demo assistant is responding."}],
            },
        )


class SeededDemoAcceptanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "isolated-demo-acceptance-signing-key"
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.database_path = self.directory / "acceptance-demo.db"
        self.database_url = sqlite_url(self.database_path)
        seed_demo_database(
            self.database_url,
            configured_database_url=sqlite_url(self.directory / "configured.db"),
            confirmed=True,
        )
        self.engine = create_engine_for_url(self.database_url)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.session_factory() as db:
            provision_initial_admin(
                db,
                full_name="Acceptance Admin",
                email="acceptance-admin@example.test",
                password="acceptance-admin-password",
            )

        self.previous_overrides = fastapi_app.dependency_overrides.copy()

        def override_get_db():
            with self.session_factory() as db:
                yield db

        fastapi_app.dependency_overrides[get_db] = override_get_db
        fastapi_app.dependency_overrides[get_assistant_provider] = (
            lambda: _StaticAssistantProvider()
        )
        self.client = TestClient(fastapi_app)

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_overrides)
        self.engine.dispose()
        self.temporary_directory.cleanup()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    def test_seeded_demo_login_lists_orders_stock_reports_exports_and_assistant(self) -> None:
        unauthenticated = self.client.get("/api/v1/products")
        self.assertEqual(unauthenticated.status_code, 401)

        login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "acceptance-admin@example.test",
                "password": "acceptance-admin-password",
            },
        )
        self.assertEqual(login.status_code, 200, login.text)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        product_list = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={"search": "flask"},
        )
        self.assertEqual(product_list.status_code, 200)
        self.assertEqual(product_list.json()["total"], 1)
        flask = product_list.json()["items"][0]

        inventory = self.client.get(
            "/api/v1/inventory",
            headers=headers,
            params={"search": "flask"},
        )
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual(inventory.json()["total"], 1)
        self.assertEqual(inventory.json()["items"][0]["quantity"], 20)
        self.assertEqual(
            self.client.get("/api/v1/customers", headers=headers).status_code,
            200,
        )
        suppliers = self.client.get("/api/v1/suppliers", headers=headers)
        self.assertEqual(suppliers.status_code, 200)
        supplier_id = suppliers.json()["items"][0]["id"]
        customers = self.client.get("/api/v1/customers", headers=headers)
        customer_id = customers.json()["items"][0]["id"]

        sale = self.client.post(
            "/api/v1/sales-orders",
            headers=headers,
            json={"customer_id": customer_id, "order_number": "ACCEPT-SO-001"},
        )
        self.assertEqual(sale.status_code, 201, sale.text)
        sale_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=headers,
            json={
                "sales_order_id": sale.json()["id"],
                "product_id": flask["id"],
                "quantity": 2,
            },
        )
        self.assertEqual(sale_item.status_code, 201, sale_item.text)
        self.assertEqual(
            self.client.get(
                f"/api/v1/sales-orders/{sale.json()['id']}/details",
                headers=headers,
            ).json()["items"][0]["quantity"],
            2,
        )
        shipped = self.client.patch(
            f"/api/v1/sales-orders/{sale.json()['id']}",
            headers=headers,
            json={"status": "shipped"},
        )
        self.assertEqual(shipped.status_code, 200, shipped.text)
        self.assertEqual(
            self.client.get(
                f"/api/v1/inventory/by-product/{flask['id']}",
                headers=headers,
            ).json()["quantity"],
            18,
        )

        cancelled_sale = self.client.post(
            "/api/v1/sales-orders",
            headers=headers,
            json={"customer_id": customer_id, "order_number": "ACCEPT-SO-002"},
        )
        self.assertEqual(cancelled_sale.status_code, 201)
        cancelled_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=headers,
            json={
                "sales_order_id": cancelled_sale.json()["id"],
                "product_id": flask["id"],
                "quantity": 3,
            },
        )
        self.assertEqual(cancelled_item.status_code, 201, cancelled_item.text)
        cancelled = self.client.patch(
            f"/api/v1/sales-orders/{cancelled_sale.json()['id']}",
            headers=headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(
            self.client.get(
                f"/api/v1/inventory/by-product/{flask['id']}",
                headers=headers,
            ).json()["quantity"],
            18,
        )

        notebook = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={"search": "notebook"},
        ).json()["items"][0]
        purchase = self.client.post(
            "/api/v1/purchase-orders",
            headers=headers,
            json={"supplier_id": supplier_id, "order_number": "ACCEPT-PO-001"},
        )
        self.assertEqual(purchase.status_code, 201, purchase.text)
        purchase_item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=headers,
            json={
                "purchase_order_id": purchase.json()["id"],
                "product_id": notebook["id"],
                "quantity": 4,
                "unit_cost": "4.00",
            },
        )
        self.assertEqual(purchase_item.status_code, 201, purchase_item.text)
        purchase_details = self.client.get(
            f"/api/v1/purchase-orders/{purchase.json()['id']}/details",
            headers=headers,
        )
        self.assertEqual(purchase_details.status_code, 200, purchase_details.text)
        self.assertEqual(purchase_details.json()["items"][0]["quantity"], 4)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/purchase-orders/{purchase.json()['id']}",
                headers=headers,
                json={"status": "approved"},
            ).status_code,
            200,
        )
        received = self.client.patch(
            f"/api/v1/purchase-orders/{purchase.json()['id']}",
            headers=headers,
            json={"status": "received"},
        )
        self.assertEqual(received.status_code, 200, received.text)
        self.assertEqual(
            self.client.get(
                f"/api/v1/inventory/by-product/{notebook['id']}",
                headers=headers,
            ).json()["quantity"],
            49,
        )

        self.assertEqual(
            self.client.get("/api/v1/reports/inventory-summary", headers=headers).status_code,
            200,
        )
        sales_report = self.client.get("/api/v1/reports/sales", headers=headers)
        self.assertEqual(sales_report.status_code, 200, sales_report.text)
        export = self.client.get("/api/v1/exports/products.csv", headers=headers)
        self.assertEqual(export.status_code, 200)
        self.assertIn("attachment;", export.headers["content-disposition"])
        self.assertIn("Trail Flask", export.text)

        assistant = self.client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"message": "Summarize the demo workspace."},
        )
        self.assertEqual(assistant.status_code, 200, assistant.text)
        self.assertEqual(
            assistant.json()["answer"],
            "The demo assistant is responding.",
        )


if __name__ == "__main__":
    unittest.main()
