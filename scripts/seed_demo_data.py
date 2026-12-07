"""Seed SYNTHETIC demo data (clearly fake) for development and demos.

Run from the backend folder, with the venv active and the database migrated:
    cd backend
    python ../scripts/seed_demo_data.py

Safe to re-run: existing records (matched by email / SKU / name) are skipped.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.supplier import Supplier  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.warehouse import Warehouse  # noqa: E402
from app.services import stock_service  # noqa: E402

DEMO_PASSWORD = "Admin@12345"  # demo only - change for anything real

USERS = [
    ("admin@smarterp.demo", "Demo Admin", "admin"),
    ("sales@smarterp.demo", "Demo Sales", "sales"),
    ("purchase@smarterp.demo", "Demo Purchase", "purchase"),
    ("warehouse@smarterp.demo", "Demo Warehouse", "warehouse"),
    ("accountant@smarterp.demo", "Demo Accountant", "accountant"),
    ("manager@smarterp.demo", "Demo Manager", "manager"),
]
CUSTOMERS = ["Demo Retail Co", "Demo Electronics Mart", "Demo Office Solutions", "Demo Campus Store"]
SUPPLIERS = [
    ("Demo Components Ltd", 7),
    ("Demo Devices Wholesale", 14),
    ("Foxconn Global Logistics (Big Company)", 5),
    ("Samsung Electronics Distribution (Big Company)", 10),
    ("Dell Enterprise Direct (Big Company)", 12),
]
# sku, name, category, cost, price, min, target
PRODUCTS = [
    ("LAP-001", "Demo Laptop 14in", "Laptops", 400, 550, 10, 30),
    ("PHN-001", "Demo Smartphone", "Phones", 150, 220, 20, 60),
    ("ACC-001", "Demo USB-C Cable", "Accessories", 2, 6, 50, 200),
    ("ACC-002", "Demo Wireless Mouse", "Accessories", 5, 14, 25, 80),
    ("MON-001", "Demo 24in Monitor", "Monitors", 90, 140, 8, 25),
]
# sku -> initial stock to receive (some intentionally low to trigger alerts)
INITIAL_STOCK = {"LAP-001": 4, "PHN-001": 45, "ACC-001": 120, "ACC-002": 10, "MON-001": 20}


def main() -> None:
    db = SessionLocal()
    try:
        for email, name, role in USERS:
            if not db.scalar(select(User).where(User.email == email)):
                db.add(User(email=email, full_name=name, role=role, hashed_password=hash_password(DEMO_PASSWORD)))
        for name in CUSTOMERS:
            if not db.scalar(select(Customer).where(Customer.name == name)):
                db.add(Customer(name=name, email=f"{name.lower().replace(' ', '.')}@example.com"))
        for name, lead in SUPPLIERS:
            if not db.scalar(select(Supplier).where(Supplier.name == name)):
                db.add(Supplier(name=name, lead_time_days=lead))
        for sku, name, cat, cost, price, mn, tgt in PRODUCTS:
            if not db.scalar(select(Product).where(Product.sku == sku)):
                db.add(Product(sku=sku, name=name, category=cat, cost_price=cost, sale_price=price, min_stock=mn, target_stock=tgt))
        warehouse = db.scalar(select(Warehouse).where(Warehouse.name == "Main Warehouse"))
        if warehouse is None:
            warehouse = Warehouse(name="Main Warehouse", location="Demo City")
            db.add(warehouse)
        db.commit()

        admin = db.scalar(select(User).where(User.email == "admin@smarterp.demo"))
        for sku, qty in INITIAL_STOCK.items():
            product = db.scalar(select(Product).where(Product.sku == sku))
            if stock_service.get_on_hand(db, product.id) == 0:
                stock_service.record_movement(
                    db,
                    product_id=product.id,
                    warehouse_id=warehouse.id,
                    movement_type="receipt",
                    quantity=qty,
                    user_id=admin.id,
                    reference="SEED",
                    note="Synthetic demo data",
                )
        print("Demo data ready.")
        print(f"Log in as admin@smarterp.demo / {DEMO_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
