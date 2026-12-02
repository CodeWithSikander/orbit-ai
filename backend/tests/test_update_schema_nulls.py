"""Tests for PATCH-style update schema null validation."""

import unittest

from pydantic import ValidationError

from app.schemas.customer_schema import CustomerUpdate
from app.schemas.employee_schema import EmployeeUpdate
from app.schemas.inventory_schema import InventoryUpdate
from app.schemas.product_schema import ProductUpdate
from app.schemas.purchase_order_item_schema import PurchaseOrderItemUpdate
from app.schemas.purchase_order_schema import PurchaseOrderUpdate
from app.schemas.sales_order_item_schema import SalesOrderItemUpdate
from app.schemas.sales_order_schema import SalesOrderUpdate
from app.schemas.supplier_schema import SupplierUpdate


UPDATE_SCHEMAS = (
    ProductUpdate,
    InventoryUpdate,
    CustomerUpdate,
    SupplierUpdate,
    EmployeeUpdate,
    SalesOrderUpdate,
    PurchaseOrderUpdate,
    SalesOrderItemUpdate,
    PurchaseOrderItemUpdate,
)

NON_NULLABLE_UPDATE_FIELDS = (
    (ProductUpdate, "name"),
    (ProductUpdate, "sku"),
    (ProductUpdate, "price"),
    (ProductUpdate, "is_active"),
    (InventoryUpdate, "reorder_level"),
    (CustomerUpdate, "full_name"),
    (CustomerUpdate, "is_active"),
    (SupplierUpdate, "company_name"),
    (SupplierUpdate, "is_active"),
    (EmployeeUpdate, "full_name"),
    (EmployeeUpdate, "email"),
    (EmployeeUpdate, "is_active"),
    (SalesOrderUpdate, "customer_id"),
    (SalesOrderUpdate, "order_number"),
    (SalesOrderUpdate, "status"),
    (SalesOrderUpdate, "order_date"),
    (PurchaseOrderUpdate, "supplier_id"),
    (PurchaseOrderUpdate, "order_number"),
    (PurchaseOrderUpdate, "status"),
    (PurchaseOrderUpdate, "order_date"),
    (SalesOrderItemUpdate, "product_id"),
    (SalesOrderItemUpdate, "quantity"),
    (SalesOrderItemUpdate, "unit_price"),
    (PurchaseOrderItemUpdate, "product_id"),
    (PurchaseOrderItemUpdate, "quantity"),
    (PurchaseOrderItemUpdate, "unit_cost"),
)


class UpdateSchemaNullTests(unittest.TestCase):
    def test_omitted_update_fields_remain_omitted(self) -> None:
        for schema in UPDATE_SCHEMAS:
            with self.subTest(schema=schema.__name__):
                payload = schema.model_validate({})
                self.assertEqual(payload.model_dump(exclude_unset=True), {})

    def test_explicit_null_is_rejected_for_non_nullable_fields(self) -> None:
        for schema, field in NON_NULLABLE_UPDATE_FIELDS:
            with self.subTest(schema=schema.__name__, field=field):
                with self.assertRaises(ValidationError):
                    schema.model_validate({field: None})

    def test_explicit_null_is_accepted_for_nullable_fields(self) -> None:
        payloads = (
            (ProductUpdate, "description"),
            (InventoryUpdate, "warehouse_location"),
            (CustomerUpdate, "email"),
            (SupplierUpdate, "address"),
            (EmployeeUpdate, "salary"),
        )

        for schema, field in payloads:
            with self.subTest(schema=schema.__name__, field=field):
                payload = schema.model_validate({field: None})
                self.assertEqual(payload.model_dump(exclude_unset=True), {field: None})

    def test_inventory_quantity_is_not_directly_updatable(self) -> None:
        with self.assertRaises(ValidationError):
            InventoryUpdate.model_validate({"quantity": 5})

    def test_order_item_quantity_and_amount_reject_null(self) -> None:
        fields = (
            (SalesOrderItemUpdate, "quantity"),
            (SalesOrderItemUpdate, "unit_price"),
            (PurchaseOrderItemUpdate, "quantity"),
            (PurchaseOrderItemUpdate, "unit_cost"),
        )

        for schema, field in fields:
            with self.subTest(schema=schema.__name__, field=field):
                with self.assertRaises(ValidationError):
                    schema.model_validate({field: None})


if __name__ == "__main__":
    unittest.main()
