"""Safe API integration workflows isolated to an in-memory SQLite database."""

from decimal import Decimal
import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.security import hash_password
from app.db.database import Base
from app.main import app as fastapi_app
from app.models.user_model import UserModel


class BusinessAPIE2ETests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "test-only-e2e-signing-key-with-adequate-length"
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
        )
        self.previous_dependency_overrides = fastapi_app.dependency_overrides.copy()

        def override_get_db():
            with self.session_factory() as db:
                yield db

        fastapi_app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(fastapi_app)
        self.password = "integration-test-only-password"

        with self.session_factory() as db:
            db.add(
                UserModel(
                    full_name="Isolated Test Administrator",
                    email="e2e-admin@example.test",
                    hashed_password=hash_password(self.password),
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_dependency_overrides)
        self.engine.dispose()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    def login(self) -> dict[str, str]:
        response = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "e2e-admin@example.test",
                "password": self.password,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def inventory_quantity(self, product_id: int, headers: dict[str, str]) -> int:
        response = self.client.get(
            f"/api/v1/inventory/by-product/{product_id}",
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["quantity"]

    @staticmethod
    def money(payload: dict[str, object], key: str) -> Decimal:
        return Decimal(str(payload[key]))

    def create_product(
        self,
        headers: dict[str, str],
        *,
        name: str,
        sku: str,
        price: str,
    ) -> dict[str, object]:
        response = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={"name": name, "sku": sku, "price": price},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_authenticated_business_workflow_and_inventory_lifecycle(self) -> None:
        headers = self.login()

        profile = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["role"], "admin")
        self.assertEqual(profile.json()["email"], "e2e-admin@example.test")

        product = self.create_product(
            headers,
            name="Integration Widget",
            sku="E2E-WIDGET",
            price="4.25",
        )
        inventory = self.client.post(
            "/api/v1/inventory",
            headers=headers,
            json={
                "product_id": product["id"],
                "quantity": 10,
                "reorder_level": 3,
                "warehouse_location": "Test aisle",
            },
        )
        self.assertEqual(inventory.status_code, 201, inventory.text)
        self.assertEqual(inventory.json()["quantity"], 10)

        customer = self.client.post(
            "/api/v1/customers",
            headers=headers,
            json={
                "full_name": "Isolated Test Customer",
                "email": "e2e-customer@example.test",
            },
        )
        self.assertEqual(customer.status_code, 201, customer.text)
        supplier = self.client.post(
            "/api/v1/suppliers",
            headers=headers,
            json={
                "company_name": "Isolated Test Supplier",
                "email": "e2e-supplier@example.test",
            },
        )
        self.assertEqual(supplier.status_code, 201, supplier.text)

        sales_order = self.client.post(
            "/api/v1/sales-orders",
            headers=headers,
            json={
                "customer_id": customer.json()["id"],
                "order_number": "E2E-SO-001",
                "total_amount": "9999.99",
            },
        )
        self.assertEqual(sales_order.status_code, 201, sales_order.text)
        self.assertEqual(self.money(sales_order.json(), "total_amount"), Decimal("0.00"))

        sales_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=headers,
            json={
                "sales_order_id": sales_order.json()["id"],
                "product_id": product["id"],
                "quantity": 2,
                "unit_price": "4.25",
                "subtotal": "9999.99",
            },
        )
        self.assertEqual(sales_item.status_code, 201, sales_item.text)
        self.assertEqual(self.money(sales_item.json(), "subtotal"), Decimal("8.50"))

        purchase_order = self.client.post(
            "/api/v1/purchase-orders",
            headers=headers,
            json={
                "supplier_id": supplier.json()["id"],
                "order_number": "E2E-PO-001",
                "total_amount": "9999.99",
            },
        )
        self.assertEqual(purchase_order.status_code, 201, purchase_order.text)
        purchase_item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=headers,
            json={
                "purchase_order_id": purchase_order.json()["id"],
                "product_id": product["id"],
                "quantity": 3,
                "unit_cost": "2.50",
                "subtotal": "8888.88",
            },
        )
        self.assertEqual(purchase_item.status_code, 201, purchase_item.text)
        self.assertEqual(self.money(purchase_item.json(), "subtotal"), Decimal("7.50"))

        sales_details = self.client.get(
            f"/api/v1/sales-orders/{sales_order.json()['id']}/details",
            headers=headers,
        )
        purchase_details = self.client.get(
            f"/api/v1/purchase-orders/{purchase_order.json()['id']}/details",
            headers=headers,
        )
        self.assertEqual(sales_details.status_code, 200, sales_details.text)
        self.assertEqual(purchase_details.status_code, 200, purchase_details.text)
        self.assertEqual(len(sales_details.json()["items"]), 1)
        self.assertEqual(len(purchase_details.json()["items"]), 1)
        self.assertEqual(
            self.money(sales_details.json(), "total_amount"),
            Decimal("8.50"),
        )
        self.assertEqual(
            self.money(purchase_details.json(), "total_amount"),
            Decimal("7.50"),
        )

        listed_products = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={"skip": 0, "limit": 1},
        )
        self.assertEqual(listed_products.status_code, 200)
        self.assertEqual(len(listed_products.json()["items"]), 1)
        self.assertEqual(listed_products.json()["total"], 1)
        self.assertEqual(listed_products.json()["skip"], 0)
        self.assertEqual(listed_products.json()["limit"], 1)

        received = self.client.patch(
            f"/api/v1/purchase-orders/{purchase_order.json()['id']}",
            headers=headers,
            json={"status": "received"},
        )
        self.assertEqual(received.status_code, 200, received.text)
        self.assertEqual(self.inventory_quantity(product["id"], headers), 13)
        repeated_receipt = self.client.patch(
            f"/api/v1/purchase-orders/{purchase_order.json()['id']}",
            headers=headers,
            json={"status": "received"},
        )
        self.assertEqual(repeated_receipt.status_code, 200, repeated_receipt.text)
        self.assertEqual(self.inventory_quantity(product["id"], headers), 13)

        shipped = self.client.patch(
            f"/api/v1/sales-orders/{sales_order.json()['id']}",
            headers=headers,
            json={"status": "shipped"},
        )
        self.assertEqual(shipped.status_code, 200, shipped.text)
        self.assertEqual(self.inventory_quantity(product["id"], headers), 11)
        repeated_shipment = self.client.patch(
            f"/api/v1/sales-orders/{sales_order.json()['id']}",
            headers=headers,
            json={"status": "shipped"},
        )
        self.assertEqual(repeated_shipment.status_code, 200, repeated_shipment.text)
        self.assertEqual(self.inventory_quantity(product["id"], headers), 11)

    def test_invalid_unauthorized_and_failed_shipment_rolls_back(self) -> None:
        unauthenticated = self.client.get("/api/v1/products")
        self.assertEqual(unauthenticated.status_code, 401)

        headers = self.login()
        invalid_product = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={"name": "Invalid", "sku": "E2E-INVALID", "price": "-0.01"},
        )
        self.assertEqual(invalid_product.status_code, 422)

        product_a = self.create_product(
            headers,
            name="Rollback Product A",
            sku="E2E-ROLLBACK-A",
            price="5.00",
        )
        product_b = self.create_product(
            headers,
            name="Rollback Product B",
            sku="E2E-ROLLBACK-B",
            price="2.00",
        )
        for product_id, quantity in ((product_a["id"], 10), (product_b["id"], 1)):
            response = self.client.post(
                "/api/v1/inventory",
                headers=headers,
                json={
                    "product_id": product_id,
                    "quantity": quantity,
                    "reorder_level": 0,
                },
            )
            self.assertEqual(response.status_code, 201, response.text)

        customer = self.client.post(
            "/api/v1/customers",
            headers=headers,
            json={"full_name": "Rollback Customer"},
        )
        self.assertEqual(customer.status_code, 201, customer.text)
        order = self.client.post(
            "/api/v1/sales-orders",
            headers=headers,
            json={
                "customer_id": customer.json()["id"],
                "order_number": "E2E-ROLLBACK-SO",
            },
        )
        self.assertEqual(order.status_code, 201, order.text)

        for product_id, quantity in ((product_a["id"], 2), (product_b["id"], 2)):
            item = self.client.post(
                "/api/v1/sales-order-items",
                headers=headers,
                json={
                    "sales_order_id": order.json()["id"],
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_price": "1.00",
                },
            )
            self.assertEqual(item.status_code, 201, item.text)

        invalid_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=headers,
            json={
                "sales_order_id": order.json()["id"],
                "product_id": product_a["id"],
                "quantity": 0,
                "unit_price": "1.00",
            },
        )
        self.assertEqual(invalid_item.status_code, 422)

        shipment = self.client.patch(
            f"/api/v1/sales-orders/{order.json()['id']}",
            headers=headers,
            json={"status": "shipped"},
        )
        self.assertEqual(shipment.status_code, 422)

        persisted_order = self.client.get(
            f"/api/v1/sales-orders/{order.json()['id']}",
            headers=headers,
        )
        self.assertEqual(persisted_order.status_code, 200)
        self.assertEqual(persisted_order.json()["status"], "pending")
        self.assertEqual(self.inventory_quantity(product_a["id"], headers), 10)
        self.assertEqual(self.inventory_quantity(product_b["id"], headers), 1)


if __name__ == "__main__":
    unittest.main()
