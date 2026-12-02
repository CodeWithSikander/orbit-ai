"""Isolated API tests for reports and streaming CSV exports."""

import csv
from datetime import datetime
from decimal import Decimal
import os
import unittest
from io import StringIO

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
from app.models.purchase_order_model import PurchaseOrderModel
from app.models.sales_order_item_model import SalesOrderItemModel
from app.models.sales_order_model import SalesOrderModel
from app.models.supplier_model import SupplierModel
from app.models.user_model import UserModel
from app.services.csv_export_service import safe_csv_cell


class BusinessReportsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_secret_key = os.environ.get("SECRET_KEY")
        os.environ["SECRET_KEY"] = "test-only-report-signing-key-with-adequate-length"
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
                full_name="Report Test Admin",
                email="report-admin@example.test",
                hashed_password="unused-test-password",
                role="admin",
            )
            employee = UserModel(
                full_name="Report Test Employee",
                email="report-employee@example.test",
                hashed_password="unused-test-password",
                role="employee",
            )
            guest = UserModel(
                full_name="Report Test Guest",
                email="report-guest@example.test",
                hashed_password="unused-test-password",
                role="guest",
            )
            db.add_all([admin, employee, guest])
            db.commit()
            self.admin_token = create_access_token(admin.id, admin.role)
            self.employee_token = create_access_token(employee.id, employee.role)
            self.guest_token = create_access_token(guest.id, guest.role)

    def tearDown(self) -> None:
        self.client.close()
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self.previous_dependency_overrides)
        self.engine.dispose()
        if self.previous_secret_key is None:
            os.environ.pop("SECRET_KEY", None)
        else:
            os.environ["SECRET_KEY"] = self.previous_secret_key

    @staticmethod
    def headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def at_utc(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    def seed_business_records(self) -> dict[str, int]:
        with self.session_factory() as db:
            customer = CustomerModel(full_name="Report Customer")
            supplier = SupplierModel(company_name="Report Supplier")
            product_a = ProductModel(
                name="Report Widget A",
                sku="REPORT-A",
                price=Decimal("10.00"),
                is_active=True,
            )
            product_b = ProductModel(
                name="Report Widget B",
                sku="REPORT-B",
                price=Decimal("20.00"),
                is_active=False,
            )
            db.add_all([customer, supplier, product_a, product_b])
            db.flush()
            db.add_all(
                [
                    InventoryModel(
                        product_id=product_a.id,
                        quantity=3,
                        reorder_level=5,
                    ),
                    InventoryModel(
                        product_id=product_b.id,
                        quantity=0,
                        reorder_level=0,
                    ),
                ]
            )
            sales_orders = [
                SalesOrderModel(
                    customer_id=customer.id,
                    order_number="SO-JAN-PENDING",
                    total_amount=Decimal("100.00"),
                    status="pending",
                    order_date=self.at_utc("2025-01-03T12:00:00Z"),
                ),
                SalesOrderModel(
                    customer_id=customer.id,
                    order_number="SO-JAN-SHIPPED",
                    total_amount=Decimal("70.00"),
                    status="shipped",
                    order_date=self.at_utc("2025-01-15T12:00:00Z"),
                ),
                SalesOrderModel(
                    customer_id=customer.id,
                    order_number="SO-JAN-CANCELLED",
                    total_amount=Decimal("900.00"),
                    status="cancelled",
                    order_date=self.at_utc("2025-01-20T12:00:00Z"),
                ),
                SalesOrderModel(
                    customer_id=customer.id,
                    order_number="SO-FEB-SHIPPED",
                    total_amount=Decimal("30.00"),
                    status="shipped",
                    order_date=self.at_utc("2025-02-02T12:00:00Z"),
                ),
            ]
            purchase_orders = [
                PurchaseOrderModel(
                    supplier_id=supplier.id,
                    order_number="PO-JAN-PENDING",
                    total_amount=Decimal("200.00"),
                    status="pending",
                    order_date=self.at_utc("2025-01-10T12:00:00Z"),
                ),
                PurchaseOrderModel(
                    supplier_id=supplier.id,
                    order_number="PO-JAN-RECEIVED",
                    total_amount=Decimal("120.00"),
                    status="received",
                    order_date=self.at_utc("2025-01-20T12:00:00Z"),
                ),
                PurchaseOrderModel(
                    supplier_id=supplier.id,
                    order_number="PO-JAN-CANCELLED",
                    total_amount=Decimal("500.00"),
                    status="cancelled",
                    order_date=self.at_utc("2025-01-25T12:00:00Z"),
                ),
            ]
            db.add_all([*sales_orders, *purchase_orders])
            db.flush()
            db.add_all(
                [
                    SalesOrderItemModel(
                        sales_order_id=sales_orders[1].id,
                        product_id=product_a.id,
                        quantity=2,
                        unit_price=Decimal("10.00"),
                        subtotal=Decimal("20.00"),
                    ),
                    SalesOrderItemModel(
                        sales_order_id=sales_orders[1].id,
                        product_id=product_b.id,
                        quantity=1,
                        unit_price=Decimal("50.00"),
                        subtotal=Decimal("50.00"),
                    ),
                    SalesOrderItemModel(
                        sales_order_id=sales_orders[2].id,
                        product_id=product_a.id,
                        quantity=100,
                        unit_price=Decimal("10.00"),
                        subtotal=Decimal("1000.00"),
                    ),
                    SalesOrderItemModel(
                        sales_order_id=sales_orders[3].id,
                        product_id=product_a.id,
                        quantity=3,
                        unit_price=Decimal("10.00"),
                        subtotal=Decimal("30.00"),
                    ),
                ]
            )
            db.commit()
            return {
                "customer_id": customer.id,
                "supplier_id": supplier.id,
                "product_a_id": product_a.id,
                "product_b_id": product_b.id,
            }

    def test_summaries_statuses_dates_cancellations_and_recent_orders(self) -> None:
        seeded = self.seed_business_records()
        headers = self.headers(self.admin_token)

        inventory = self.client.get(
            "/api/v1/reports/inventory-summary",
            headers=headers,
        )
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual(
            inventory.json(),
            {
                "total_products": 2,
                "active_products": 1,
                "inventory_records": 2,
                "low_stock_items": 2,
                "out_of_stock_items": 1,
            },
        )

        sales = self.client.get(
            "/api/v1/reports/sales",
            headers=headers,
            params={"date_from": "2025-01-01", "date_to": "2025-01-31"},
        )
        self.assertEqual(sales.status_code, 200, sales.text)
        self.assertEqual(sales.json()["total_orders"], 3)
        self.assertEqual(
            sales.json()["status_counts"],
            {"pending": 1, "confirmed": 0, "shipped": 1, "cancelled": 1},
        )
        self.assertEqual(sales.json()["completed_sales_value"], "70.00")

        purchases = self.client.get(
            "/api/v1/reports/purchases",
            headers=headers,
            params={"date_from": "2025-01-01", "date_to": "2025-01-31"},
        )
        self.assertEqual(purchases.status_code, 200, purchases.text)
        self.assertEqual(purchases.json()["total_orders"], 3)
        self.assertEqual(
            purchases.json()["status_counts"],
            {"pending": 1, "approved": 0, "received": 1, "cancelled": 1},
        )
        self.assertEqual(purchases.json()["received_purchase_value"], "120.00")

        one_day = self.client.get(
            "/api/v1/reports/sales",
            headers=headers,
            params={"date_from": "2025-01-15", "date_to": "2025-01-15"},
        )
        self.assertEqual(one_day.status_code, 200)
        self.assertEqual(one_day.json()["total_orders"], 1)

        invalid_range = self.client.get(
            "/api/v1/reports/sales",
            headers=headers,
            params={"date_from": "2025-02-01", "date_to": "2025-01-01"},
        )
        self.assertEqual(invalid_range.status_code, 422)

        top_products = self.client.get(
            "/api/v1/reports/top-selling-products",
            headers=headers,
        )
        self.assertEqual(top_products.status_code, 200, top_products.text)
        self.assertEqual(top_products.json()[0]["product_id"], seeded["product_a_id"])
        self.assertEqual(top_products.json()[0]["units_sold"], 5)
        self.assertEqual(top_products.json()[0]["sales_value"], "50.00")
        self.assertEqual(len(top_products.json()), 2)

        recent_sales = self.client.get(
            "/api/v1/reports/recent-sales-orders",
            headers=headers,
            params={"limit": 1},
        )
        self.assertEqual(recent_sales.status_code, 200)
        self.assertEqual(recent_sales.json()[0]["order_number"], "SO-FEB-SHIPPED")
        self.assertEqual(recent_sales.json()[0]["party_name"], "Report Customer")
        order_date = recent_sales.json()[0]["order_date"]
        parsed_order_date = datetime.fromisoformat(order_date.replace("Z", "+00:00"))
        self.assertIsNotNone(parsed_order_date.utcoffset())

        recent_purchases = self.client.get(
            "/api/v1/reports/recent-purchase-orders",
            headers=headers,
            params={"limit": 1},
        )
        self.assertEqual(recent_purchases.status_code, 200)
        self.assertEqual(
            recent_purchases.json()[0]["order_number"],
            "PO-JAN-CANCELLED",
        )
        self.assertEqual(
            recent_purchases.json()[0]["party_name"],
            "Report Supplier",
        )

        invalid_limit = self.client.get(
            "/api/v1/reports/top-selling-products",
            headers=headers,
            params={"limit": 51},
        )
        self.assertEqual(invalid_limit.status_code, 422)

    def test_empty_reports_and_authentication(self) -> None:
        headers = self.headers(self.employee_token)
        inventory = self.client.get(
            "/api/v1/reports/inventory-summary",
            headers=headers,
        )
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual(inventory.json()["total_products"], 0)
        self.assertEqual(inventory.json()["low_stock_items"], 0)

        sales = self.client.get("/api/v1/reports/sales", headers=headers)
        self.assertEqual(sales.status_code, 200)
        self.assertEqual(sales.json()["total_orders"], 0)
        self.assertEqual(sales.json()["completed_sales_value"], "0.00")

        top_products = self.client.get(
            "/api/v1/reports/top-selling-products",
            headers=headers,
        )
        self.assertEqual(top_products.status_code, 200)
        self.assertEqual(top_products.json(), [])

        unauthenticated = self.client.get("/api/v1/reports/sales")
        self.assertEqual(unauthenticated.status_code, 401)
        unauthorized_export = self.client.get("/api/v1/exports/products.csv")
        self.assertEqual(unauthorized_export.status_code, 401)
        forbidden_report = self.client.get(
            "/api/v1/reports/sales",
            headers=self.headers(self.guest_token),
        )
        self.assertEqual(forbidden_report.status_code, 403)
        forbidden_export = self.client.get(
            "/api/v1/exports/products.csv",
            headers=self.headers(self.guest_token),
        )
        self.assertEqual(forbidden_export.status_code, 403)

    def test_csv_exports_filter_all_rows_escape_cells_and_preserve_headers(self) -> None:
        self.seed_business_records()
        with self.session_factory() as db:
            db.add_all(
                [
                    ProductModel(
                        name=f"Export product {index}",
                        sku=f"EXPORT-{index:02d}",
                        price=Decimal("1.00"),
                        is_active=True,
                    )
                    for index in range(11)
                ]
            )
            db.add(
                ProductModel(
                    name='=SUM(1,1), "formula"',
                    sku="EXPORT-FORMULA",
                    price=Decimal("1.00"),
                    is_active=True,
                )
            )
            db.add(
                ProductModel(
                    name="Inactive export product",
                    sku="EXPORT-INACTIVE",
                    price=Decimal("1.00"),
                    is_active=False,
                )
            )
            db.commit()

        headers = self.headers(self.admin_token)
        products = self.client.get(
            "/api/v1/exports/products.csv",
            headers=headers,
            params={"search": "EXPORT-", "is_active": "true"},
        )
        self.assertEqual(products.status_code, 200)
        self.assertIn("text/csv", products.headers["content-type"])
        self.assertIn(
            'attachment; filename="products.csv"',
            products.headers["content-disposition"],
        )
        product_rows = list(csv.reader(StringIO(products.text)))
        self.assertEqual(product_rows[0], ["ID", "Name", "SKU", "Description", "Price", "Active"])
        self.assertEqual(len(product_rows), 13)
        formula_row = next(row for row in product_rows if row[2] == "EXPORT-FORMULA")
        self.assertEqual(formula_row[1], '\'=SUM(1,1), "formula"')

        inventory = self.client.get(
            "/api/v1/exports/inventory.csv",
            headers=headers,
            params={"search": "REPORT", "stock": "out-of-stock"},
        )
        inventory_rows = list(csv.reader(StringIO(inventory.text)))
        self.assertEqual(
            inventory_rows[0],
            ["ID", "Product ID", "Quantity", "Reorder Level", "Location"],
        )
        self.assertEqual(len(inventory_rows), 2)

        customers = self.client.get(
            "/api/v1/exports/customers.csv",
            headers=headers,
            params={"search": "Report Customer"},
        )
        customer_rows = list(csv.reader(StringIO(customers.text)))
        self.assertEqual(
            customer_rows[0],
            ["ID", "Full Name", "Email", "Phone", "Address", "Active"],
        )
        self.assertEqual(customer_rows[1][1], "Report Customer")

        suppliers = self.client.get(
            "/api/v1/exports/suppliers.csv",
            headers=headers,
            params={"search": "Report Supplier"},
        )
        supplier_rows = list(csv.reader(StringIO(suppliers.text)))
        self.assertEqual(
            supplier_rows[0],
            [
                "ID",
                "Company Name",
                "Contact Person",
                "Email",
                "Phone",
                "Address",
                "Active",
            ],
        )
        self.assertEqual(supplier_rows[1][1], "Report Supplier")

        sales = self.client.get(
            "/api/v1/exports/sales-orders.csv",
            headers=headers,
            params={
                "search": "SO-JAN",
                "status": "shipped",
                "date_from": "2025-01-01",
                "date_to": "2025-01-31",
            },
        )
        sales_rows = list(csv.reader(StringIO(sales.text)))
        self.assertEqual(
            sales_rows[0],
            [
                "ID",
                "Customer ID",
                "Order Number",
                "Status",
                "Total Amount",
                "Order Date (UTC)",
            ],
        )
        self.assertEqual(len(sales_rows), 2)
        self.assertIn("SO-JAN-SHIPPED", sales.text)

        purchases = self.client.get(
            "/api/v1/exports/purchase-orders.csv",
            headers=headers,
            params={"search": "PO-JAN", "status": "received"},
        )
        purchase_rows = list(csv.reader(StringIO(purchases.text)))
        self.assertEqual(
            purchase_rows[0],
            [
                "ID",
                "Supplier ID",
                "Order Number",
                "Status",
                "Total Amount",
                "Order Date (UTC)",
            ],
        )
        self.assertEqual(len(purchase_rows), 2)
        self.assertIn("PO-JAN-RECEIVED", purchases.text)

    def test_csv_formula_prefixes_and_filter_validation(self) -> None:
        for prefix in ("=", "+", "-", "@", " \t=", "\t", "\r", "\n"):
            with self.subTest(prefix=prefix):
                self.assertTrue(safe_csv_cell(prefix + "1+1").startswith("'"))
        self.assertEqual(safe_csv_cell(Decimal("-1.00")), Decimal("-1.00"))

        invalid_search = self.client.get(
            "/api/v1/exports/products.csv",
            headers=self.headers(self.admin_token),
            params={"search": "x" * 101},
        )
        self.assertEqual(invalid_search.status_code, 422)
        invalid_status = self.client.get(
            "/api/v1/exports/sales-orders.csv",
            headers=self.headers(self.admin_token),
            params={"status": "processing"},
        )
        self.assertEqual(invalid_status.status_code, 422)
        invalid_range = self.client.get(
            "/api/v1/exports/purchase-orders.csv",
            headers=self.headers(self.admin_token),
            params={"date_from": "2025-03-01", "date_to": "2025-01-01"},
        )
        self.assertEqual(invalid_range.status_code, 422)


if __name__ == "__main__":
    unittest.main()
