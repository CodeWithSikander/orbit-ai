"""Restrict order-item parent deletion and enforce numeric checks.

Revision ID: 9c4e7a1b2d60
Revises: 0de77c3f70ae
"""
from typing import Sequence, Union

from alembic import op


revision: str = "9c4e7a1b2d60"
down_revision: Union[str, Sequence[str], None] = "0de77c3f70ae"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Match PostgreSQL's generated FK name and name SQLite's initially unnamed FKs.
_FK_NAMING_CONVENTION = {"fk": "%(table_name)s_%(column_0_name)s_fkey"}


def upgrade() -> None:
    """Apply numeric checks and restrict deletion of orders with items."""
    with op.batch_alter_table("products") as batch_op:
        batch_op.create_check_constraint(
            "ck_products_price_nonnegative",
            "price >= 0",
        )

    with op.batch_alter_table("employees") as batch_op:
        batch_op.create_check_constraint(
            "ck_employees_salary_nonnegative",
            "salary >= 0",
        )

    with op.batch_alter_table("inventory") as batch_op:
        batch_op.create_check_constraint(
            "ck_inventory_quantity_nonnegative",
            "quantity >= 0",
        )
        batch_op.create_check_constraint(
            "ck_inventory_reorder_level_nonnegative",
            "reorder_level >= 0",
        )

    with op.batch_alter_table(
        "sales_order_items",
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            op.f("sales_order_items_sales_order_id_fkey"),
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            op.f("sales_order_items_sales_order_id_fkey"),
            "sales_orders",
            ["sales_order_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_check_constraint(
            "ck_sales_order_items_quantity_positive",
            "quantity > 0",
        )
        batch_op.create_check_constraint(
            "ck_sales_order_items_unit_price_nonnegative",
            "unit_price >= 0",
        )
        batch_op.create_check_constraint(
            "ck_sales_order_items_subtotal_nonnegative",
            "subtotal >= 0",
        )

    with op.batch_alter_table(
        "purchase_order_items",
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            op.f("purchase_order_items_purchase_order_id_fkey"),
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            op.f("purchase_order_items_purchase_order_id_fkey"),
            "purchase_orders",
            ["purchase_order_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_check_constraint(
            "ck_purchase_order_items_quantity_positive",
            "quantity > 0",
        )
        batch_op.create_check_constraint(
            "ck_purchase_order_items_unit_cost_nonnegative",
            "unit_cost >= 0",
        )
        batch_op.create_check_constraint(
            "ck_purchase_order_items_subtotal_nonnegative",
            "subtotal >= 0",
        )


def downgrade() -> None:
    """Remove numeric checks and restore cascading order-item foreign keys."""
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_constraint(
            "ck_products_price_nonnegative",
            type_="check",
        )

    with op.batch_alter_table("employees") as batch_op:
        batch_op.drop_constraint(
            "ck_employees_salary_nonnegative",
            type_="check",
        )

    with op.batch_alter_table("inventory") as batch_op:
        batch_op.drop_constraint(
            "ck_inventory_quantity_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_inventory_reorder_level_nonnegative",
            type_="check",
        )

    with op.batch_alter_table(
        "sales_order_items",
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            "ck_sales_order_items_quantity_positive",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_sales_order_items_unit_price_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_sales_order_items_subtotal_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            op.f("sales_order_items_sales_order_id_fkey"),
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            op.f("sales_order_items_sales_order_id_fkey"),
            "sales_orders",
            ["sales_order_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table(
        "purchase_order_items",
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            "ck_purchase_order_items_quantity_positive",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_purchase_order_items_unit_cost_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_purchase_order_items_subtotal_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            op.f("purchase_order_items_purchase_order_id_fkey"),
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            op.f("purchase_order_items_purchase_order_id_fkey"),
            "purchase_orders",
            ["purchase_order_id"],
            ["id"],
            ondelete="CASCADE",
        )
