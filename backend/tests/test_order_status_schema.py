"""Tests for sales and purchase order status schema validation."""

import unittest

from pydantic import ValidationError

from app.schemas.purchase_order_schema import PurchaseOrderCreate, PurchaseOrderUpdate
from app.schemas.sales_order_schema import SalesOrderCreate, SalesOrderUpdate


ORDER_STATUS_CASES = (
    (
        SalesOrderCreate,
        SalesOrderUpdate,
        {"customer_id": 1, "order_number": "SO-STATUS-TEST"},
        ("pending", "confirmed", "shipped", "cancelled"),
    ),
    (
        PurchaseOrderCreate,
        PurchaseOrderUpdate,
        {"supplier_id": 1, "order_number": "PO-STATUS-TEST"},
        ("pending", "approved", "received", "cancelled"),
    ),
)


class OrderStatusSchemaTests(unittest.TestCase):
    def test_existing_statuses_are_accepted_on_create_and_update(self) -> None:
        for create_schema, update_schema, create_data, statuses in ORDER_STATUS_CASES:
            for value in statuses:
                with self.subTest(schema=create_schema.__name__, status=value):
                    create_schema.model_validate({**create_data, "status": value})
                    update_schema.model_validate({"status": value})

    def test_invalid_and_empty_statuses_are_rejected_on_create_and_update(self) -> None:
        for create_schema, update_schema, create_data, _statuses in ORDER_STATUS_CASES:
            for value in ("invalid", "", None):
                with self.subTest(schema=create_schema.__name__, status=value):
                    with self.assertRaises(ValidationError):
                        create_schema.model_validate({**create_data, "status": value})
                    with self.assertRaises(ValidationError):
                        update_schema.model_validate({"status": value})

    def test_omitted_update_status_is_allowed_and_remains_unset(self) -> None:
        for _create_schema, update_schema, _create_data, _statuses in ORDER_STATUS_CASES:
            with self.subTest(schema=update_schema.__name__):
                payload = update_schema.model_validate({})
                self.assertEqual(payload.model_dump(exclude_unset=True), {})

    def test_create_status_defaults_to_pending(self) -> None:
        for create_schema, _update_schema, create_data, _statuses in ORDER_STATUS_CASES:
            with self.subTest(schema=create_schema.__name__):
                payload = create_schema.model_validate(create_data)
                self.assertEqual(payload.status, "pending")


if __name__ == "__main__":
    unittest.main()
