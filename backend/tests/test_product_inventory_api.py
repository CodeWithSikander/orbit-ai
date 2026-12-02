"""API tests for product and inventory management."""

import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.exceptions import ValidationAppError
from app.core.security import create_access_token
from app.main import app as fastapi_app
from app.db.database import Base
from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.models.user_model import UserModel
from app.services.inventory_service import inventory_service


class ProductInventoryAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "test-only-product-inventory-secret"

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

        with self.session_factory() as db:
            admin = UserModel(
                full_name="Admin User",
                email="admin-api@example.com",
                hashed_password="unused-test-hash",
                role="admin",
            )
            employee = UserModel(
                full_name="Employee User",
                email="employee-api@example.com",
                hashed_password="unused-test-hash",
                role="employee",
            )
            self.product = ProductModel(
                name="Base Product",
                sku="API-BASE",
                price=10,
            )
            db.add_all([admin, employee, self.product])
            db.flush()
            inventory = InventoryModel(
                product_id=self.product.id,
                quantity=5,
                reorder_level=5,
            )
            db.add(inventory)
            db.commit()
            self.product_id = self.product.id
            self.inventory_id = inventory.id
            self.admin_token = create_access_token(admin.id, admin.role)
            self.employee_token = create_access_token(employee.id, employee.role)

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_dependency_overrides)
        self.engine.dispose()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    def headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def test_product_crud_pagination_and_delete_guard(self) -> None:
        headers = self.headers(self.admin_token)
        created = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "Second Product",
                "sku": "API-SECOND",
                "price": "4.50",
            },
        )
        self.assertEqual(created.status_code, 201)
        product_id = created.json()["id"]

        listed = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={"skip": 0, "limit": 1},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["total"], 2)
        self.assertEqual(len(listed.json()["items"]), 1)

        fetched = self.client.get(f"/api/v1/products/{product_id}", headers=headers)
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["sku"], "API-SECOND")

        updated = self.client.patch(
            f"/api/v1/products/{product_id}",
            headers=headers,
            json={"price": "5.25"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["price"], "5.25")

        blocked_delete = self.client.delete(
            f"/api/v1/products/{self.product_id}",
            headers=headers,
        )
        self.assertEqual(blocked_delete.status_code, 409)

        deleted = self.client.delete(f"/api/v1/products/{product_id}", headers=headers)
        self.assertEqual(deleted.status_code, 204)

    def test_inventory_lookup_update_adjustment_and_low_stock(self) -> None:
        headers = self.headers(self.admin_token)
        lookup = self.client.get(
            f"/api/v1/inventory/by-product/{self.product_id}",
            headers=headers,
        )
        self.assertEqual(lookup.status_code, 200)
        self.assertEqual(lookup.json()["quantity"], 5)

        listed = self.client.get("/api/v1/inventory", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["total"], 1)

        low_stock = self.client.get("/api/v1/inventory/low-stock", headers=headers)
        self.assertEqual(low_stock.status_code, 200)
        self.assertEqual(low_stock.json()["total"], 1)

        reorder_update = self.client.patch(
            f"/api/v1/inventory/{self.inventory_id}",
            headers=headers,
            json={"reorder_level": 7},
        )
        self.assertEqual(reorder_update.status_code, 200)
        self.assertEqual(reorder_update.json()["reorder_level"], 7)

        direct_quantity_update = self.client.patch(
            f"/api/v1/inventory/{self.inventory_id}",
            headers=headers,
            json={"quantity": 99},
        )
        self.assertEqual(direct_quantity_update.status_code, 422)

        increased = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=headers,
            json={"direction": "increase", "quantity": 3},
        )
        self.assertEqual(increased.status_code, 200)
        self.assertEqual(increased.json()["quantity"], 8)

        decreased = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=headers,
            json={"direction": "decrease", "quantity": 2},
        )
        self.assertEqual(decreased.status_code, 200)
        self.assertEqual(decreased.json()["quantity"], 6)

        low_stock_after_decrease = self.client.get(
            "/api/v1/inventory/low-stock",
            headers=headers,
        )
        self.assertEqual(low_stock_after_decrease.json()["total"], 1)

        insufficient = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=headers,
            json={"direction": "decrease", "quantity": 7},
        )
        self.assertEqual(insufficient.status_code, 422)
        unchanged = self.client.get(
            f"/api/v1/inventory/by-product/{self.product_id}",
            headers=headers,
        )
        self.assertEqual(unchanged.json()["quantity"], 6)

        invalid_amount = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=headers,
            json={"direction": "increase", "quantity": 0},
        )
        self.assertEqual(invalid_amount.status_code, 422)

        zeroed = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=headers,
            json={"direction": "decrease", "quantity": 6},
        )
        self.assertEqual(zeroed.status_code, 200)
        self.assertEqual(zeroed.json()["quantity"], 0)
        inventory_report = self.client.get(
            "/api/v1/reports/inventory-summary",
            headers=headers,
        )
        self.assertEqual(inventory_report.status_code, 200)
        self.assertEqual(inventory_report.json()["low_stock_items"], 1)
        self.assertEqual(inventory_report.json()["out_of_stock_items"], 1)

    def test_inventory_missing_product_or_record_returns_not_found(self) -> None:
        headers = self.headers(self.admin_token)
        missing_product = self.client.get(
            "/api/v1/inventory/by-product/9999",
            headers=headers,
        )
        self.assertEqual(missing_product.status_code, 404)

        created_product = self.client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "name": "No Inventory Product",
                "sku": "API-NO-INVENTORY",
                "price": "1.00",
            },
        )
        self.assertEqual(created_product.status_code, 201)
        product_id = created_product.json()["id"]

        missing_inventory = self.client.get(
            f"/api/v1/inventory/by-product/{product_id}",
            headers=headers,
        )
        self.assertEqual(missing_inventory.status_code, 404)

        missing_adjustment_inventory = self.client.post(
            f"/api/v1/inventory/by-product/{product_id}/adjust",
            headers=headers,
            json={"direction": "increase", "quantity": 1},
        )
        self.assertEqual(missing_adjustment_inventory.status_code, 404)

        created_inventory = self.client.post(
            "/api/v1/inventory",
            headers=headers,
            json={
                "product_id": product_id,
                "quantity": 0,
                "reorder_level": 4,
                "warehouse_location": "Back room",
            },
        )
        self.assertEqual(created_inventory.status_code, 201, created_inventory.text)
        self.assertEqual(created_inventory.json()["warehouse_location"], "Back room")

        updated_inventory = self.client.patch(
            f"/api/v1/inventory/{created_inventory.json()['id']}",
            headers=headers,
            json={"reorder_level": 6, "warehouse_location": "Aisle 2"},
        )
        self.assertEqual(updated_inventory.status_code, 200)
        self.assertEqual(updated_inventory.json()["reorder_level"], 6)
        self.assertEqual(updated_inventory.json()["warehouse_location"], "Aisle 2")

        duplicate_inventory = self.client.post(
            "/api/v1/inventory",
            headers=headers,
            json={"product_id": product_id},
        )
        self.assertEqual(duplicate_inventory.status_code, 409)

    def test_business_lists_search_filter_and_paginate_on_the_database(self) -> None:
        headers = self.headers(self.admin_token)
        for index in range(12):
            product = self.client.post(
                "/api/v1/products",
                headers=headers,
                json={
                    "name": f"Searchable Gadget {index:02d}",
                    "sku": f"FILTER-GADGET-{index:02d}",
                    "price": "2.00",
                    "is_active": index != 11,
                },
            )
            self.assertEqual(product.status_code, 201, product.text)
            product_id = product.json()["id"]
            inventory = self.client.post(
                "/api/v1/inventory",
                headers=headers,
                json={
                    "product_id": product_id,
                    "quantity": 0 if index < 2 else 5,
                    "reorder_level": 5,
                },
            )
            self.assertEqual(inventory.status_code, 201, inventory.text)

        product_page = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={
                "search": "gadget",
                "is_active": "true",
                "skip": 0,
                "limit": 10,
            },
        )
        self.assertEqual(product_page.status_code, 200)
        self.assertEqual(product_page.json()["total"], 11)
        self.assertEqual(len(product_page.json()["items"]), 10)

        last_product_page = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={
                "search": "gadget",
                "is_active": "true",
                "skip": 10,
                "limit": 10,
            },
        )
        self.assertEqual(last_product_page.status_code, 200)
        self.assertEqual(last_product_page.json()["total"], 11)
        self.assertEqual(len(last_product_page.json()["items"]), 1)

        no_products = self.client.get(
            "/api/v1/products",
            headers=headers,
            params={"search": "no matching product"},
        )
        self.assertEqual(no_products.status_code, 200)
        self.assertEqual(no_products.json()["total"], 0)
        self.assertEqual(no_products.json()["items"], [])

        low_stock = self.client.get(
            "/api/v1/inventory",
            headers=headers,
            params={"search": "gadget", "stock": "low"},
        )
        self.assertEqual(low_stock.status_code, 200)
        self.assertEqual(low_stock.json()["total"], 12)
        out_of_stock = self.client.get(
            "/api/v1/inventory",
            headers=headers,
            params={"search": "gadget", "stock": "out-of-stock"},
        )
        self.assertEqual(out_of_stock.status_code, 200)
        self.assertEqual(out_of_stock.json()["total"], 2)

        customer_ids = []
        for name, active in (
            ("Searchable Customer", True),
            ("Searchable Inactive Customer", False),
        ):
            customer = self.client.post(
                "/api/v1/customers",
                headers=headers,
                json={"full_name": name, "is_active": active},
            )
            self.assertEqual(customer.status_code, 201, customer.text)
            customer_ids.append(customer.json()["id"])

        customer_results = self.client.get(
            "/api/v1/customers",
            headers=headers,
            params={"search": "searchable", "is_active": "true"},
        )
        self.assertEqual(customer_results.status_code, 200)
        self.assertEqual(customer_results.json()["total"], 1)

        supplier_ids = []
        for name, active in (
            ("Searchable Supply Co", True),
            ("Searchable Inactive Supply Co", False),
        ):
            supplier = self.client.post(
                "/api/v1/suppliers",
                headers=headers,
                json={"company_name": name, "is_active": active},
            )
            self.assertEqual(supplier.status_code, 201, supplier.text)
            supplier_ids.append(supplier.json()["id"])

        supplier_results = self.client.get(
            "/api/v1/suppliers",
            headers=headers,
            params={"search": "searchable", "is_active": "false"},
        )
        self.assertEqual(supplier_results.status_code, 200)
        self.assertEqual(supplier_results.json()["total"], 1)

        for order_number, status in (
            ("FILTER-SO-001", "pending"),
            ("FILTER-SO-002", "confirmed"),
            ("FILTER-SO-003", "pending"),
        ):
            created = self.client.post(
                "/api/v1/sales-orders",
                headers=headers,
                json={
                    "customer_id": customer_ids[0],
                    "order_number": order_number,
                },
            )
            self.assertEqual(created.status_code, 201, created.text)
            if status != "pending":
                updated = self.client.patch(
                    f"/api/v1/sales-orders/{created.json()['id']}",
                    headers=headers,
                    json={"status": status},
                )
                self.assertEqual(updated.status_code, 200, updated.text)

        sales_results = self.client.get(
            "/api/v1/sales-orders",
            headers=headers,
            params={"search": "Searchable Customer", "status": "pending"},
        )
        self.assertEqual(sales_results.status_code, 200)
        self.assertEqual(sales_results.json()["total"], 2)
        self.assertTrue(
            all(item["status"] == "pending" for item in sales_results.json()["items"])
        )

        for order_number, status in (
            ("FILTER-PO-001", "pending"),
            ("FILTER-PO-002", "received"),
        ):
            created = self.client.post(
                "/api/v1/purchase-orders",
                headers=headers,
                json={
                    "supplier_id": supplier_ids[0],
                    "order_number": order_number,
                },
            )
            self.assertEqual(created.status_code, 201, created.text)
            if status != "pending":
                updated = self.client.patch(
                    f"/api/v1/purchase-orders/{created.json()['id']}",
                    headers=headers,
                    json={"status": status},
                )
                self.assertEqual(updated.status_code, 200, updated.text)

        purchase_results = self.client.get(
            "/api/v1/purchase-orders",
            headers=headers,
            params={"search": "FILTER-PO", "status": "received"},
        )
        self.assertEqual(purchase_results.status_code, 200)
        self.assertEqual(purchase_results.json()["total"], 1)

        invalid_queries = (
            ("/api/v1/products", {"limit": 101}),
            ("/api/v1/customers", {"search": "x" * 101}),
            ("/api/v1/inventory", {"stock": "almost-empty"}),
            ("/api/v1/sales-orders", {"status": "processing"}),
            ("/api/v1/purchase-orders", {"status": "processing"}),
        )
        for endpoint, params in invalid_queries:
            with self.subTest(endpoint=endpoint, params=list(params)):
                response = self.client.get(
                    endpoint,
                    headers=headers,
                    params=params,
                )
                self.assertEqual(response.status_code, 422)

        unauthorized = self.client.get(
            "/api/v1/products",
            params={"search": "gadget"},
        )
        self.assertEqual(unauthorized.status_code, 401)
        employee_read = self.client.get(
            "/api/v1/products",
            headers=self.headers(self.employee_token),
            params={"search": "gadget", "is_active": "true"},
        )
        self.assertEqual(employee_read.status_code, 200)

    def test_authentication_and_role_permissions_are_enforced(self) -> None:
        unauthenticated_read = self.client.get("/api/v1/products")
        self.assertEqual(unauthenticated_read.status_code, 401)

        unauthenticated_adjustment = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            json={"direction": "increase", "quantity": 1},
        )
        self.assertEqual(unauthenticated_adjustment.status_code, 401)

        employee_headers = self.headers(self.employee_token)
        employee_read = self.client.get(
            "/api/v1/inventory",
            headers=employee_headers,
        )
        self.assertEqual(employee_read.status_code, 200)

        employee_product_create = self.client.post(
            "/api/v1/products",
            headers=employee_headers,
            json={
                "name": "Forbidden Product",
                "sku": "API-FORBIDDEN",
                "price": "1.00",
            },
        )
        self.assertEqual(employee_product_create.status_code, 403)

        employee_adjustment = self.client.post(
            f"/api/v1/inventory/by-product/{self.product_id}/adjust",
            headers=employee_headers,
            json={"direction": "increase", "quantity": 1},
        )
        self.assertEqual(employee_adjustment.status_code, 403)

    def test_inventory_service_rejects_nonpositive_adjustment(self) -> None:
        with self.session_factory() as db:
            with self.assertRaises(ValidationAppError):
                inventory_service.adjust_stock(
                    db,
                    self.product_id,
                    0,
                    "increase",
                )


if __name__ == "__main__":
    unittest.main()
