"""API tests for customer, supplier, sales, and purchase workflows."""

from decimal import Decimal
import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.security import create_access_token
from app.db.database import Base
from app.main import app as fastapi_app
from app.models.customer_model import CustomerModel
from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.models.supplier_model import SupplierModel
from app.models.user_model import UserModel


class BusinessWorkflowAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "test-only-business-workflow-secret"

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
                full_name="Workflow Admin",
                email="workflow-admin@example.com",
                hashed_password="unused-test-hash",
                role="admin",
            )
            employee = UserModel(
                full_name="Workflow Employee",
                email="workflow-employee@example.com",
                hashed_password="unused-test-hash",
                role="employee",
            )
            customer = CustomerModel(
                full_name="Workflow Customer",
                email="workflow-customer@example.com",
            )
            supplier = SupplierModel(
                company_name="Workflow Supplier",
                email="workflow-supplier@example.com",
            )
            product_a = ProductModel(
                name="Workflow Product A",
                sku="WORKFLOW-A",
                price=Decimal("10.00"),
            )
            product_b = ProductModel(
                name="Workflow Product B",
                sku="WORKFLOW-B",
                price=Decimal("3.00"),
            )
            db.add_all(
                [admin, employee, customer, supplier, product_a, product_b]
            )
            db.flush()
            inventory_a = InventoryModel(
                product_id=product_a.id,
                quantity=10,
                reorder_level=2,
            )
            inventory_b = InventoryModel(
                product_id=product_b.id,
                quantity=2,
                reorder_level=1,
            )
            db.add_all([inventory_a, inventory_b])
            db.commit()

            self.admin_token = create_access_token(admin.id, admin.role)
            self.employee_token = create_access_token(employee.id, employee.role)
            self.customer_id = customer.id
            self.supplier_id = supplier.id
            self.product_a_id = product_a.id
            self.product_b_id = product_b.id
            self.inventory_a_id = inventory_a.id
            self.inventory_b_id = inventory_b.id

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_dependency_overrides)
        self.engine.dispose()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    @property
    def admin_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.admin_token}"}

    @property
    def employee_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.employee_token}"}

    @staticmethod
    def decimal_value(payload: dict[str, object], field: str) -> Decimal:
        return Decimal(str(payload[field]))

    def create_sales_order(self, order_number: str, **fields: object):
        return self.client.post(
            "/api/v1/sales-orders",
            headers=self.admin_headers,
            json={
                "customer_id": self.customer_id,
                "order_number": order_number,
                **fields,
            },
        )

    def create_purchase_order(self, order_number: str, **fields: object):
        return self.client.post(
            "/api/v1/purchase-orders",
            headers=self.admin_headers,
            json={
                "supplier_id": self.supplier_id,
                "order_number": order_number,
                **fields,
            },
        )

    def test_customer_and_supplier_crud_and_order_delete_guards(self) -> None:
        customer = self.client.post(
            "/api/v1/customers",
            headers=self.admin_headers,
            json={"full_name": "Additional Customer", "email": "additional-customer@example.com"},
        )
        self.assertEqual(customer.status_code, 201)
        customer_id = customer.json()["id"]

        customer_list = self.client.get(
            "/api/v1/customers",
            headers=self.admin_headers,
            params={"skip": 0, "limit": 1},
        )
        self.assertEqual(customer_list.status_code, 200)
        self.assertEqual(customer_list.json()["total"], 2)
        self.assertEqual(len(customer_list.json()["items"]), 1)

        customer_read = self.client.get(
            f"/api/v1/customers/{customer_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(customer_read.status_code, 200)
        self.assertEqual(customer_read.json()["email"], "additional-customer@example.com")

        customer_update = self.client.patch(
            f"/api/v1/customers/{customer_id}",
            headers=self.admin_headers,
            json={"full_name": "Updated Customer"},
        )
        self.assertEqual(customer_update.status_code, 200)
        self.assertEqual(customer_update.json()["full_name"], "Updated Customer")
        self.assertEqual(
            self.client.delete(
                f"/api/v1/customers/{customer_id}",
                headers=self.admin_headers,
            ).status_code,
            204,
        )

        supplier = self.client.post(
            "/api/v1/suppliers",
            headers=self.admin_headers,
            json={
                "company_name": "Additional Supplier",
                "email": "additional-supplier@example.com",
            },
        )
        self.assertEqual(supplier.status_code, 201)
        supplier_id = supplier.json()["id"]

        supplier_list = self.client.get(
            "/api/v1/suppliers",
            headers=self.admin_headers,
            params={"skip": 0, "limit": 1},
        )
        self.assertEqual(supplier_list.status_code, 200)
        self.assertEqual(supplier_list.json()["total"], 2)

        supplier_read = self.client.get(
            f"/api/v1/suppliers/{supplier_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(supplier_read.status_code, 200)

        supplier_update = self.client.patch(
            f"/api/v1/suppliers/{supplier_id}",
            headers=self.admin_headers,
            json={"company_name": "Updated Supplier"},
        )
        self.assertEqual(supplier_update.status_code, 200)
        self.assertEqual(supplier_update.json()["company_name"], "Updated Supplier")
        self.assertEqual(
            self.client.delete(
                f"/api/v1/suppliers/{supplier_id}",
                headers=self.admin_headers,
            ).status_code,
            204,
        )

        sales_order = self.create_sales_order("SO-CUSTOMER-GUARD")
        purchase_order = self.create_purchase_order("PO-SUPPLIER-GUARD")
        self.assertEqual(sales_order.status_code, 201)
        self.assertEqual(purchase_order.status_code, 201)
        self.assertEqual(
            self.client.delete(
                f"/api/v1/customers/{self.customer_id}",
                headers=self.admin_headers,
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/suppliers/{self.supplier_id}",
                headers=self.admin_headers,
            ).status_code,
            409,
        )

    def test_sales_order_items_totals_details_and_shipping(self) -> None:
        invalid_customer = self.client.post(
            "/api/v1/sales-orders",
            headers=self.admin_headers,
            json={"customer_id": 9999, "order_number": "SO-MISSING-CUSTOMER"},
        )
        self.assertEqual(invalid_customer.status_code, 404)

        created = self.create_sales_order(
            "SO-WORKFLOW-001",
            total_amount="99999.99",
        )
        self.assertEqual(created.status_code, 201)
        order_id = created.json()["id"]
        self.assertEqual(self.decimal_value(created.json(), "total_amount"), Decimal("0.00"))

        first_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=self.admin_headers,
            json={
                "sales_order_id": order_id,
                "product_id": self.product_a_id,
                "quantity": 2,
                "subtotal": "99999.99",
            },
        )
        self.assertEqual(first_item.status_code, 201)
        first_item_id = first_item.json()["id"]
        self.assertEqual(self.decimal_value(first_item.json(), "unit_price"), Decimal("10.00"))
        self.assertEqual(self.decimal_value(first_item.json(), "subtotal"), Decimal("20.00"))

        second_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=self.admin_headers,
            json={
                "sales_order_id": order_id,
                "product_id": self.product_b_id,
                "quantity": 3,
                "unit_price": "4.00",
            },
        )
        self.assertEqual(second_item.status_code, 201)
        second_item_id = second_item.json()["id"]

        order_list = self.client.get(
            "/api/v1/sales-orders",
            headers=self.admin_headers,
            params={"skip": 0, "limit": 1},
        )
        self.assertEqual(order_list.status_code, 200)
        self.assertEqual(order_list.json()["total"], 1)

        details = self.client.get(
            f"/api/v1/sales-orders/{order_id}/details",
            headers=self.admin_headers,
        )
        self.assertEqual(details.status_code, 200)
        self.assertEqual(len(details.json()["items"]), 2)
        self.assertEqual(self.decimal_value(details.json(), "total_amount"), Decimal("32.00"))

        invalid_product_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=self.admin_headers,
            json={
                "sales_order_id": order_id,
                "product_id": 9999,
                "quantity": 1,
            },
        )
        self.assertEqual(invalid_product_item.status_code, 404)

        invalid_quantity = self.client.patch(
            f"/api/v1/sales-order-items/{first_item_id}",
            headers=self.admin_headers,
            json={"quantity": 0},
        )
        self.assertEqual(invalid_quantity.status_code, 422)

        invalid_price = self.client.patch(
            f"/api/v1/sales-order-items/{first_item_id}",
            headers=self.admin_headers,
            json={"unit_price": "-0.01"},
        )
        self.assertEqual(invalid_price.status_code, 422)

        updated_item = self.client.patch(
            f"/api/v1/sales-order-items/{first_item_id}",
            headers=self.admin_headers,
            json={"quantity": 3, "unit_price": "11.00", "subtotal": "1.00"},
        )
        self.assertEqual(updated_item.status_code, 200)
        self.assertEqual(self.decimal_value(updated_item.json(), "subtotal"), Decimal("33.00"))
        updated_order = self.client.get(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(self.decimal_value(updated_order.json(), "total_amount"), Decimal("45.00"))

        removed = self.client.delete(
            f"/api/v1/sales-order-items/{second_item_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(removed.status_code, 204)
        order_after_remove = self.client.get(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(
            self.decimal_value(order_after_remove.json(), "total_amount"),
            Decimal("33.00"),
        )

        confirmed = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "confirmed"},
        )
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

        shipped = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "shipped"},
        )
        self.assertEqual(shipped.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 7)

        repeated_shipment = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "shipped"},
        )
        self.assertEqual(repeated_shipment.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 7)

        cancelled_shipment = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_shipment.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 7)

        item_edit_after_ship = self.client.patch(
            f"/api/v1/sales-order-items/{first_item_id}",
            headers=self.admin_headers,
            json={"quantity": 4},
        )
        self.assertEqual(item_edit_after_ship.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 7)

        item_add_after_ship = self.client.post(
            "/api/v1/sales-order-items",
            headers=self.admin_headers,
            json={
                "sales_order_id": order_id,
                "product_id": self.product_a_id,
                "quantity": 1,
            },
        )
        self.assertEqual(item_add_after_ship.status_code, 422)
        item_delete_after_ship = self.client.delete(
            f"/api/v1/sales-order-items/{first_item_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(item_delete_after_ship.status_code, 422)
        persisted_sales_details = self.client.get(
            f"/api/v1/sales-orders/{order_id}/details",
            headers=self.admin_headers,
        )
        self.assertEqual(len(persisted_sales_details.json()["items"]), 1)
        self.assertEqual(
            self.decimal_value(persisted_sales_details.json(), "total_amount"),
            Decimal("33.00"),
        )

        invalid_status = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "delivered"},
        )
        self.assertEqual(invalid_status.status_code, 422)

        protected_delete = self.client.delete(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(protected_delete.status_code, 409)

    def test_multi_product_movements_are_applied_once_across_both_workflows(self) -> None:
        sales = self.create_sales_order("SO-MULTI-MOVEMENT")
        self.assertEqual(sales.status_code, 201)
        sales_id = sales.json()["id"]
        for product_id, quantity in (
            (self.product_a_id, 2),
            (self.product_b_id, 1),
        ):
            item = self.client.post(
                "/api/v1/sales-order-items",
                headers=self.admin_headers,
                json={
                    "sales_order_id": sales_id,
                    "product_id": product_id,
                    "quantity": quantity,
                },
            )
            self.assertEqual(item.status_code, 201, item.text)

        confirmed = self.client.patch(
            f"/api/v1/sales-orders/{sales_id}",
            headers=self.admin_headers,
            json={"status": "confirmed"},
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)

        for _attempt in range(2):
            shipped = self.client.patch(
                f"/api/v1/sales-orders/{sales_id}",
                headers=self.admin_headers,
                json={"status": "shipped"},
            )
            self.assertEqual(shipped.status_code, 200, shipped.text)
            self.assertEqual(self.get_inventory_quantity(self.product_a_id), 8)
            self.assertEqual(self.get_inventory_quantity(self.product_b_id), 1)

        purchase = self.create_purchase_order("PO-MULTI-MOVEMENT")
        self.assertEqual(purchase.status_code, 201)
        purchase_id = purchase.json()["id"]
        for product_id, quantity in (
            (self.product_a_id, 3),
            (self.product_b_id, 2),
        ):
            item = self.client.post(
                "/api/v1/purchase-order-items",
                headers=self.admin_headers,
                json={
                    "purchase_order_id": purchase_id,
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_cost": "1.00",
                },
            )
            self.assertEqual(item.status_code, 201, item.text)

        approved = self.client.patch(
            f"/api/v1/purchase-orders/{purchase_id}",
            headers=self.admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 8)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 1)

        for _attempt in range(2):
            received = self.client.patch(
                f"/api/v1/purchase-orders/{purchase_id}",
                headers=self.admin_headers,
                json={"status": "received"},
            )
            self.assertEqual(received.status_code, 200, received.text)
            self.assertEqual(self.get_inventory_quantity(self.product_a_id), 11)
            self.assertEqual(self.get_inventory_quantity(self.product_b_id), 3)

    def test_purchase_order_items_totals_details_and_receiving(self) -> None:
        invalid_supplier = self.client.post(
            "/api/v1/purchase-orders",
            headers=self.admin_headers,
            json={"supplier_id": 9999, "order_number": "PO-MISSING-SUPPLIER"},
        )
        self.assertEqual(invalid_supplier.status_code, 404)

        created = self.create_purchase_order(
            "PO-WORKFLOW-001",
            total_amount="99999.99",
        )
        self.assertEqual(created.status_code, 201)
        order_id = created.json()["id"]
        self.assertEqual(self.decimal_value(created.json(), "total_amount"), Decimal("0.00"))

        item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=self.admin_headers,
            json={
                "purchase_order_id": order_id,
                "product_id": self.product_b_id,
                "quantity": 4,
                "unit_cost": "2.50",
                "subtotal": "88888.88",
            },
        )
        self.assertEqual(item.status_code, 201)
        item_id = item.json()["id"]
        self.assertEqual(self.decimal_value(item.json(), "subtotal"), Decimal("10.00"))

        details = self.client.get(
            f"/api/v1/purchase-orders/{order_id}/details",
            headers=self.admin_headers,
        )
        self.assertEqual(details.status_code, 200)
        self.assertEqual(len(details.json()["items"]), 1)
        self.assertEqual(self.decimal_value(details.json(), "total_amount"), Decimal("10.00"))

        second_item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=self.admin_headers,
            json={
                "purchase_order_id": order_id,
                "product_id": self.product_a_id,
                "quantity": 2,
                "unit_cost": "1.25",
            },
        )
        self.assertEqual(second_item.status_code, 201, second_item.text)
        multi_item_order = self.client.get(
            f"/api/v1/purchase-orders/{order_id}/details",
            headers=self.admin_headers,
        )
        self.assertEqual(len(multi_item_order.json()["items"]), 2)
        self.assertEqual(
            self.decimal_value(multi_item_order.json(), "total_amount"),
            Decimal("12.50"),
        )

        invalid_product_item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=self.admin_headers,
            json={
                "purchase_order_id": order_id,
                "product_id": 9999,
                "quantity": 1,
                "unit_cost": "1.00",
            },
        )
        self.assertEqual(invalid_product_item.status_code, 404)

        invalid_cost = self.client.patch(
            f"/api/v1/purchase-order-items/{item_id}",
            headers=self.admin_headers,
            json={"unit_cost": "-1.00"},
        )
        self.assertEqual(invalid_cost.status_code, 422)

        updated_item = self.client.patch(
            f"/api/v1/purchase-order-items/{item_id}",
            headers=self.admin_headers,
            json={"quantity": 5, "unit_cost": "3.00", "subtotal": "0.01"},
        )
        self.assertEqual(updated_item.status_code, 200)
        self.assertEqual(self.decimal_value(updated_item.json(), "subtotal"), Decimal("15.00"))
        updated_order = self.client.get(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(self.decimal_value(updated_order.json(), "total_amount"), Decimal("17.50"))

        approved = self.client.patch(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

        received = self.client.patch(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "received"},
        )
        self.assertEqual(received.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 7)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 12)

        repeated_receipt = self.client.patch(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "received"},
        )
        self.assertEqual(repeated_receipt.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 7)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 12)

        cancelled_receipt = self.client.patch(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_receipt.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 7)

        item_edit_after_receipt = self.client.patch(
            f"/api/v1/purchase-order-items/{item_id}",
            headers=self.admin_headers,
            json={"quantity": 6},
        )
        self.assertEqual(item_edit_after_receipt.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 7)
        persisted_purchase_details = self.client.get(
            f"/api/v1/purchase-orders/{order_id}/details",
            headers=self.admin_headers,
        )
        self.assertEqual(len(persisted_purchase_details.json()["items"]), 2)
        self.assertEqual(
            self.decimal_value(persisted_purchase_details.json(), "total_amount"),
            Decimal("17.50"),
        )

        protected_delete = self.client.delete(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(protected_delete.status_code, 409)

    def test_sales_shipment_rolls_back_all_stock_changes_on_insufficient_stock(self) -> None:
        created = self.create_sales_order("SO-ROLLBACK-001")
        self.assertEqual(created.status_code, 201)
        order_id = created.json()["id"]

        for product_id, quantity in (
            (self.product_a_id, 2),
            (self.product_b_id, 3),
        ):
            response = self.client.post(
                "/api/v1/sales-order-items",
                headers=self.admin_headers,
                json={
                    "sales_order_id": order_id,
                    "product_id": product_id,
                    "quantity": quantity,
                },
            )
            self.assertEqual(response.status_code, 201)

        shipment = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "shipped"},
        )
        self.assertEqual(shipment.status_code, 422)
        order = self.client.get(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(order.json()["status"], "pending")
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)

    def test_purchase_receipt_rolls_back_when_an_item_has_no_inventory(self) -> None:
        product_without_inventory = self.client.post(
            "/api/v1/products",
            headers=self.admin_headers,
            json={
                "name": "No Stock Record",
                "sku": "WORKFLOW-NO-STOCK",
                "price": "5.00",
            },
        )
        self.assertEqual(product_without_inventory.status_code, 201)
        missing_inventory_product_id = product_without_inventory.json()["id"]

        created = self.create_purchase_order("PO-ROLLBACK-001")
        self.assertEqual(created.status_code, 201)
        order_id = created.json()["id"]

        for product_id in (self.product_a_id, missing_inventory_product_id):
            response = self.client.post(
                "/api/v1/purchase-order-items",
                headers=self.admin_headers,
                json={
                    "purchase_order_id": order_id,
                    "product_id": product_id,
                    "quantity": 2,
                    "unit_cost": "1.00",
                },
            )
            self.assertEqual(response.status_code, 201)

        receipt = self.client.patch(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
            json={"status": "received"},
        )
        self.assertEqual(receipt.status_code, 404)
        order = self.client.get(
            f"/api/v1/purchase-orders/{order_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(order.json()["status"], "pending")
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

    def test_order_cancellation_and_invalid_transitions_do_not_move_stock(self) -> None:
        sales_create_as_shipped = self.create_sales_order(
            "SO-CREATE-SHIPPED",
            status="shipped",
        )
        self.assertEqual(sales_create_as_shipped.status_code, 422)

        sales = self.create_sales_order("SO-CANCEL-PENDING")
        self.assertEqual(sales.status_code, 201)
        sales_id = sales.json()["id"]
        sales_item = self.client.post(
            "/api/v1/sales-order-items",
            headers=self.admin_headers,
            json={
                "sales_order_id": sales_id,
                "product_id": self.product_a_id,
                "quantity": 2,
            },
        )
        self.assertEqual(sales_item.status_code, 201)
        cancelled_sales = self.client.patch(
            f"/api/v1/sales-orders/{sales_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_sales.status_code, 200, cancelled_sales.text)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

        invalid_sales_transition = self.client.patch(
            f"/api/v1/sales-orders/{sales_id}",
            headers=self.admin_headers,
            json={"status": "shipped"},
        )
        self.assertEqual(invalid_sales_transition.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

        confirmed_sales = self.create_sales_order("SO-CANCEL-CONFIRMED")
        self.assertEqual(confirmed_sales.status_code, 201)
        confirmed_sales_id = confirmed_sales.json()["id"]
        confirmed = self.client.patch(
            f"/api/v1/sales-orders/{confirmed_sales_id}",
            headers=self.admin_headers,
            json={"status": "confirmed"},
        )
        self.assertEqual(confirmed.status_code, 200)
        regress_sales = self.client.patch(
            f"/api/v1/sales-orders/{confirmed_sales_id}",
            headers=self.admin_headers,
            json={"status": "pending"},
        )
        self.assertEqual(regress_sales.status_code, 422)
        cancelled_confirmed = self.client.patch(
            f"/api/v1/sales-orders/{confirmed_sales_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_confirmed.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_a_id), 10)

        purchase_create_as_received = self.create_purchase_order(
            "PO-CREATE-RECEIVED",
            status="received",
        )
        self.assertEqual(purchase_create_as_received.status_code, 422)

        purchase = self.create_purchase_order("PO-CANCEL-PENDING")
        self.assertEqual(purchase.status_code, 201)
        purchase_id = purchase.json()["id"]
        purchase_item = self.client.post(
            "/api/v1/purchase-order-items",
            headers=self.admin_headers,
            json={
                "purchase_order_id": purchase_id,
                "product_id": self.product_b_id,
                "quantity": 3,
                "unit_cost": "2.00",
            },
        )
        self.assertEqual(purchase_item.status_code, 201)
        cancelled_purchase = self.client.patch(
            f"/api/v1/purchase-orders/{purchase_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_purchase.status_code, 200, cancelled_purchase.text)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)

        invalid_purchase_transition = self.client.patch(
            f"/api/v1/purchase-orders/{purchase_id}",
            headers=self.admin_headers,
            json={"status": "received"},
        )
        self.assertEqual(invalid_purchase_transition.status_code, 422)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)

        approved_purchase = self.create_purchase_order("PO-CANCEL-APPROVED")
        self.assertEqual(approved_purchase.status_code, 201)
        approved_purchase_id = approved_purchase.json()["id"]
        approved = self.client.patch(
            f"/api/v1/purchase-orders/{approved_purchase_id}",
            headers=self.admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approved.status_code, 200)
        regress_purchase = self.client.patch(
            f"/api/v1/purchase-orders/{approved_purchase_id}",
            headers=self.admin_headers,
            json={"status": "pending"},
        )
        self.assertEqual(regress_purchase.status_code, 422)
        cancelled_approved = self.client.patch(
            f"/api/v1/purchase-orders/{approved_purchase_id}",
            headers=self.admin_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancelled_approved.status_code, 200)
        self.assertEqual(self.get_inventory_quantity(self.product_b_id), 2)

    def test_employee_cannot_mutate_business_records(self) -> None:
        unauthenticated = self.client.post(
            "/api/v1/customers",
            json={"full_name": "Unauthenticated"},
        )
        self.assertEqual(unauthenticated.status_code, 401)

        employee_customer = self.client.post(
            "/api/v1/customers",
            headers=self.employee_headers,
            json={"full_name": "Employee Attempt"},
        )
        self.assertEqual(employee_customer.status_code, 403)

        order = self.create_sales_order("SO-RBAC-001")
        self.assertEqual(order.status_code, 201)
        order_id = order.json()["id"]

        employee_update = self.client.patch(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.employee_headers,
            json={"status": "confirmed"},
        )
        self.assertEqual(employee_update.status_code, 403)

        employee_delete = self.client.delete(
            f"/api/v1/sales-orders/{order_id}",
            headers=self.employee_headers,
        )
        self.assertEqual(employee_delete.status_code, 403)

    def get_inventory_quantity(self, product_id: int) -> int:
        response = self.client.get(
            f"/api/v1/inventory/by-product/{product_id}",
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["quantity"]


if __name__ == "__main__":
    unittest.main()
