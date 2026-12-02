"""Tests that orders with line items cannot be deleted."""

from datetime import datetime, timezone
from decimal import Decimal
import unittest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.exceptions import ConflictError
from app.models import (
    Base,
    CustomerModel,
    ProductModel,
    PurchaseOrderItemModel,
    PurchaseOrderModel,
    SalesOrderItemModel,
    SalesOrderModel,
    SupplierModel,
)
from app.services.purchase_order_service import purchase_order_service
from app.services.sales_order_service import sales_order_service


class OrderDeletionTests(unittest.TestCase):
    def setUp(self) -> None:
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

        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

        supplier = SupplierModel(company_name="Test Supplier")
        customer = CustomerModel(full_name="Test Customer")
        product = ProductModel(name="Test Product", sku="TEST-001", price=Decimal("5.00"))
        self.purchase_order = PurchaseOrderModel(
            supplier=supplier,
            order_number="PO-TEST-001",
            order_date=datetime.now(timezone.utc),
        )
        self.sales_order = SalesOrderModel(
            customer=customer,
            order_number="SO-TEST-001",
            order_date=datetime.now(timezone.utc),
        )
        self.session.add_all(
            [
                supplier,
                customer,
                product,
                self.purchase_order,
                self.sales_order,
                PurchaseOrderItemModel(
                    purchase_order=self.purchase_order,
                    product=product,
                    quantity=1,
                    unit_cost=Decimal("5.00"),
                    subtotal=Decimal("5.00"),
                ),
                SalesOrderItemModel(
                    sales_order=self.sales_order,
                    product=product,
                    quantity=1,
                    unit_price=Decimal("5.00"),
                    subtotal=Decimal("5.00"),
                ),
            ]
        )
        self.session.commit()

    def tearDown(self) -> None:
        self.session.close()
        self.engine.dispose()

    def test_purchase_order_with_items_cannot_be_deleted(self) -> None:
        with self.assertRaises(ConflictError):
            purchase_order_service.delete(self.session, self.purchase_order.id)

        self.assertIsNotNone(self.session.get(PurchaseOrderModel, self.purchase_order.id))
        self.assertEqual(self.session.query(PurchaseOrderItemModel).count(), 1)

    def test_sales_order_with_items_cannot_be_deleted(self) -> None:
        with self.assertRaises(ConflictError):
            sales_order_service.delete(self.session, self.sales_order.id)

        self.assertIsNotNone(self.session.get(SalesOrderModel, self.sales_order.id))
        self.assertEqual(self.session.query(SalesOrderItemModel).count(), 1)

    def test_order_item_foreign_keys_restrict_parent_deletion(self) -> None:
        purchase_order_fk = next(
            iter(PurchaseOrderItemModel.__table__.c.purchase_order_id.foreign_keys)
        )
        sales_order_fk = next(
            iter(SalesOrderItemModel.__table__.c.sales_order_id.foreign_keys)
        )

        self.assertEqual(purchase_order_fk.ondelete, "RESTRICT")
        self.assertEqual(sales_order_fk.ondelete, "RESTRICT")


if __name__ == "__main__":
    unittest.main()
