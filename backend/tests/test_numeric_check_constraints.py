"""Tests for numeric database CHECK constraints."""

from datetime import datetime, timezone
from decimal import Decimal
import unittest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.base_model import Base
from app.models.customer_model import CustomerModel
from app.models.employee_model import EmployeeModel
from app.models.inventory_model import InventoryModel
from app.models.product_model import ProductModel
from app.models.purchase_order_item_model import PurchaseOrderItemModel
from app.models.purchase_order_model import PurchaseOrderModel
from app.models.sales_order_item_model import SalesOrderItemModel
from app.models.sales_order_model import SalesOrderModel
from app.models.supplier_model import SupplierModel


class NumericCheckConstraintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

        self.product = ProductModel(
            name="Test Product",
            sku="TEST-001",
            price=Decimal("10.00"),
        )
        customer = CustomerModel(full_name="Test Customer")
        supplier = SupplierModel(company_name="Test Supplier")
        self.sales_order = SalesOrderModel(
            customer=customer,
            order_number="SO-TEST-001",
            order_date=datetime.now(timezone.utc),
        )
        self.purchase_order = PurchaseOrderModel(
            supplier=supplier,
            order_number="PO-TEST-001",
            order_date=datetime.now(timezone.utc),
        )
        self.session.add_all(
            [
                self.product,
                customer,
                supplier,
                self.sales_order,
                self.purchase_order,
            ]
        )
        self.session.commit()

    def tearDown(self) -> None:
        self.session.close()
        self.engine.dispose()

    def _assert_rejected(self, instance: object) -> None:
        self.session.add(instance)
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

    def test_check_constraint_metadata(self) -> None:
        expected = {
            ProductModel: {"ck_products_price_nonnegative"},
            EmployeeModel: {"ck_employees_salary_nonnegative"},
            InventoryModel: {
                "ck_inventory_quantity_nonnegative",
                "ck_inventory_reorder_level_nonnegative",
            },
            SalesOrderItemModel: {
                "ck_sales_order_items_quantity_positive",
                "ck_sales_order_items_unit_price_nonnegative",
                "ck_sales_order_items_subtotal_nonnegative",
            },
            PurchaseOrderItemModel: {
                "ck_purchase_order_items_quantity_positive",
                "ck_purchase_order_items_unit_cost_nonnegative",
                "ck_purchase_order_items_subtotal_nonnegative",
            },
        }

        for model, expected_names in expected.items():
            with self.subTest(model=model.__name__):
                actual_names = {
                    constraint.name
                    for constraint in model.__table__.constraints
                    if constraint.name is not None
                }
                self.assertTrue(expected_names.issubset(actual_names))

    def test_negative_product_price_is_rejected(self) -> None:
        self._assert_rejected(
            ProductModel(
                name="Invalid Product",
                sku="NEGATIVE-PRICE",
                price=Decimal("-0.01"),
            )
        )

    def test_negative_employee_salary_is_rejected(self) -> None:
        self._assert_rejected(
            EmployeeModel(
                full_name="Invalid Employee",
                email="invalid@example.com",
                salary=Decimal("-0.01"),
            )
        )

    def test_negative_inventory_quantity_is_rejected(self) -> None:
        self._assert_rejected(
            InventoryModel(product_id=self.product.id, quantity=-1, reorder_level=0)
        )

    def test_negative_inventory_reorder_level_is_rejected(self) -> None:
        self._assert_rejected(
            InventoryModel(product_id=self.product.id, quantity=0, reorder_level=-1)
        )

    def test_nonpositive_sales_order_item_quantity_is_rejected(self) -> None:
        self._assert_rejected(
            SalesOrderItemModel(
                sales_order_id=self.sales_order.id,
                product_id=self.product.id,
                quantity=0,
                unit_price=Decimal("0.00"),
                subtotal=Decimal("0.00"),
            )
        )

    def test_negative_sales_order_item_unit_price_is_rejected(self) -> None:
        self._assert_rejected(
            SalesOrderItemModel(
                sales_order_id=self.sales_order.id,
                product_id=self.product.id,
                quantity=1,
                unit_price=Decimal("-0.01"),
                subtotal=Decimal("0.00"),
            )
        )

    def test_negative_sales_order_item_subtotal_is_rejected(self) -> None:
        self._assert_rejected(
            SalesOrderItemModel(
                sales_order_id=self.sales_order.id,
                product_id=self.product.id,
                quantity=1,
                unit_price=Decimal("0.00"),
                subtotal=Decimal("-0.01"),
            )
        )

    def test_nonpositive_purchase_order_item_quantity_is_rejected(self) -> None:
        self._assert_rejected(
            PurchaseOrderItemModel(
                purchase_order_id=self.purchase_order.id,
                product_id=self.product.id,
                quantity=0,
                unit_cost=Decimal("0.00"),
                subtotal=Decimal("0.00"),
            )
        )

    def test_negative_purchase_order_item_unit_cost_is_rejected(self) -> None:
        self._assert_rejected(
            PurchaseOrderItemModel(
                purchase_order_id=self.purchase_order.id,
                product_id=self.product.id,
                quantity=1,
                unit_cost=Decimal("-0.01"),
                subtotal=Decimal("0.00"),
            )
        )

    def test_negative_purchase_order_item_subtotal_is_rejected(self) -> None:
        self._assert_rejected(
            PurchaseOrderItemModel(
                purchase_order_id=self.purchase_order.id,
                product_id=self.product.id,
                quantity=1,
                unit_cost=Decimal("0.00"),
                subtotal=Decimal("-0.01"),
            )
        )

    def test_valid_boundary_values_are_accepted(self) -> None:
        zero_price_product = ProductModel(
            name="Free Product",
            sku="FREE-001",
            price=Decimal("0.00"),
        )
        zero_salary_employee = EmployeeModel(
            full_name="Zero Salary Employee",
            email="zero-salary@example.com",
            salary=Decimal("0.00"),
        )
        unsalaried_employee = EmployeeModel(
            full_name="Unspecified Salary Employee",
            email="unspecified-salary@example.com",
            salary=None,
        )
        inventory = InventoryModel(
            product_id=self.product.id,
            quantity=0,
            reorder_level=0,
        )
        sales_item = SalesOrderItemModel(
            sales_order_id=self.sales_order.id,
            product_id=self.product.id,
            quantity=1,
            unit_price=Decimal("0.00"),
            subtotal=Decimal("0.00"),
        )
        purchase_item = PurchaseOrderItemModel(
            purchase_order_id=self.purchase_order.id,
            product_id=self.product.id,
            quantity=1,
            unit_cost=Decimal("0.00"),
            subtotal=Decimal("0.00"),
        )

        self.session.add_all(
            [
                zero_price_product,
                zero_salary_employee,
                unsalaried_employee,
                inventory,
                sales_item,
                purchase_item,
            ]
        )
        self.session.commit()

        self.assertIsNotNone(zero_price_product.id)
        self.assertIsNotNone(zero_salary_employee.id)
        self.assertIsNotNone(unsalaried_employee.id)
        self.assertIsNotNone(inventory.id)
        self.assertIsNotNone(sales_item.id)
        self.assertIsNotNone(purchase_item.id)


if __name__ == "__main__":
    unittest.main()
