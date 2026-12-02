"""Safe creation of a new, isolated fictional demo database."""

from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import resolve_database_url
from app.core.exceptions import AppError
from app.db.engine import create_engine_for_url
from app.models import Base
from app.schemas.customer_schema import CustomerCreate
from app.schemas.inventory_schema import InventoryCreate
from app.schemas.product_schema import ProductCreate
from app.schemas.purchase_order_item_schema import PurchaseOrderItemCreate
from app.schemas.purchase_order_schema import PurchaseOrderCreate
from app.schemas.sales_order_item_schema import SalesOrderItemCreate
from app.schemas.sales_order_schema import SalesOrderCreate, SalesOrderUpdate
from app.schemas.supplier_schema import SupplierCreate
from app.services.customer_service import customer_service
from app.services.inventory_service import inventory_service
from app.services.product_service import product_service
from app.services.purchase_order_item_service import purchase_order_item_service
from app.services.purchase_order_service import purchase_order_service
from app.services.sales_order_item_service import sales_order_item_service
from app.services.sales_order_service import sales_order_service
from app.services.supplier_service import supplier_service


class DemoSeedError(ValueError):
    """Raised when demo seeding is unsafe or cannot be completed safely."""


def _resolve_new_demo_target(
    database_url: str, configured_database_url: str
) -> tuple[str, Path]:
    try:
        target_url = resolve_database_url(database_url)
        configured_url = resolve_database_url(configured_database_url)
        target = make_url(target_url)
        configured = make_url(configured_url)
    except (RuntimeError, ValueError):
        raise DemoSeedError("A valid explicit demo database URL is required.") from None

    if target.get_backend_name() != "sqlite":
        raise DemoSeedError("Demo seeding only supports a dedicated SQLite file.")
    if target.database in (None, "", ":memory:") or target.query or target.host:
        raise DemoSeedError("Demo seeding requires a SQLite file path without URL options.")

    if configured.get_backend_name() == "sqlite" and configured.database not in (
        None,
        "",
        ":memory:",
    ):
        if Path(target.database).resolve() == Path(configured.database).resolve():
            raise DemoSeedError(
                "The demo target matches DATABASE_URL; choose a separate database file."
            )

    target_path = Path(target.database)
    if target_path.exists() or target_path.is_symlink():
        raise DemoSeedError(
            "The demo target already exists. Seeding never modifies an existing database."
        )
    if not target_path.parent.is_dir():
        raise DemoSeedError("The parent directory for the demo database must already exist.")
    return target_url, target_path


def seed_demo_records(db: Session) -> None:
    """Create fictional business data through existing schema and service rules."""
    bottle = product_service.create(
        db,
        ProductCreate(
            name="Trail Flask",
            sku="DEMO-FLASK-01",
            description="Fictional insulated flask for the local demo.",
            price="24.50",
        ),
    )
    lamp = product_service.create(
        db,
        ProductCreate(
            name="Studio Desk Lamp",
            sku="DEMO-LAMP-01",
            description="Fictional adjustable desk lamp for the local demo.",
            price="39.95",
        ),
    )
    notebook = product_service.create(
        db,
        ProductCreate(
            name="Field Notebook Set",
            sku="DEMO-NOTEBOOK-01",
            description="Fictional recycled-paper notebooks for the local demo.",
            price="6.25",
        ),
    )

    for product, quantity, reorder_level in (
        (bottle, 20, 5),
        (lamp, 12, 4),
        (notebook, 45, 10),
    ):
        inventory_service.create(
            db,
            InventoryCreate(
                product_id=product.id,
                quantity=quantity,
                reorder_level=reorder_level,
                warehouse_location="Demo Warehouse",
            ),
        )

    customer = customer_service.create(
        db,
        CustomerCreate(
            full_name="Taylor Demo",
            email="taylor.demo@example.test",
            phone="555-0101",
            address="100 Example Road, Demo City",
        ),
    )
    second_customer = customer_service.create(
        db,
        CustomerCreate(
            full_name="Riley Sample",
            email="riley.sample@example.test",
            phone="555-0102",
            address="200 Sample Avenue, Demo City",
        ),
    )
    supplier = supplier_service.create(
        db,
        SupplierCreate(
            company_name="Fictional Outdoor Supply",
            contact_person="Casey Example",
            email="supply@example.test",
            phone="555-0201",
            address="10 Vendor Lane, Demo City",
        ),
    )

    pending_sale = sales_order_service.create(
        db,
        SalesOrderCreate(customer_id=customer.id, order_number="DEMO-SO-001"),
    )
    sales_order_item_service.create(
        db,
        SalesOrderItemCreate(
            sales_order_id=pending_sale.id,
            product_id=bottle.id,
            quantity=2,
        ),
    )
    sales_order_item_service.create(
        db,
        SalesOrderItemCreate(
            sales_order_id=pending_sale.id,
            product_id=notebook.id,
            quantity=3,
        ),
    )

    cancelled_sale = sales_order_service.create(
        db,
        SalesOrderCreate(
            customer_id=second_customer.id,
            order_number="DEMO-SO-002",
        ),
    )
    sales_order_item_service.create(
        db,
        SalesOrderItemCreate(
            sales_order_id=cancelled_sale.id,
            product_id=lamp.id,
            quantity=1,
        ),
    )
    sales_order_service.update(
        db,
        cancelled_sale.id,
        SalesOrderUpdate(status="cancelled"),
    )

    pending_purchase = purchase_order_service.create(
        db,
        PurchaseOrderCreate(supplier_id=supplier.id, order_number="DEMO-PO-001"),
    )
    purchase_order_item_service.create(
        db,
        PurchaseOrderItemCreate(
            purchase_order_id=pending_purchase.id,
            product_id=bottle.id,
            quantity=10,
            unit_cost="15.00",
        ),
    )
    purchase_order_item_service.create(
        db,
        PurchaseOrderItemCreate(
            purchase_order_id=pending_purchase.id,
            product_id=lamp.id,
            quantity=5,
            unit_cost="25.00",
        ),
    )


def seed_demo_database(
    database_url: str,
    *,
    configured_database_url: str,
    confirmed: bool,
) -> Path:
    """Create and seed a new SQLite file, refusing every existing target."""
    if not confirmed:
        raise DemoSeedError(
            "Demo seeding requires the explicit --confirm-demo-seed opt-in."
        )
    target_url, target_path = _resolve_new_demo_target(
        database_url, configured_database_url
    )

    try:
        with target_path.open("xb"):
            pass
    except FileExistsError:
        raise DemoSeedError(
            "The demo target already exists. Seeding never modifies an existing database."
        ) from None
    except OSError:
        raise DemoSeedError("The new demo database file could not be created.") from None

    engine = None
    try:
        engine = create_engine_for_url(target_url)
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
        )
        with session_factory() as db:
            seed_demo_records(db)
    except (AppError, OSError, SQLAlchemyError, RuntimeError, ValueError):
        raise DemoSeedError(
            "Seeding failed. The new target was not removed and may be partial; "
            "inspect it and choose a different path for another attempt."
        ) from None
    finally:
        if engine is not None:
            engine.dispose()
    return target_path
