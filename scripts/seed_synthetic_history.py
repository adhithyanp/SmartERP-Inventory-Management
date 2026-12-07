"""Add ~20 weeks of CLEARLY LABELLED synthetic receipts/deliveries so charts and forecasts have data.

Run from the backend folder (venv active, database migrated, demo data already seeded):
    cd backend
    python ../scripts/seed_demo_data.py            # once, creates users/products/warehouse
    python ../scripts/seed_synthetic_history.py    # this script

What it does
  * Every record it creates has a reference starting with "SYNTH-" and a note saying it is
    synthetic, so it can always be told apart from real data.
  * It first removes the earlier demo 'SEED' receipts and any previous 'SYNTH-' records, so it is
    safe to run again (the output is the same for the same day).
  * It REFUSES to run if the ledger contains any other movements (for example ones you entered
    by hand), so it can never mix with or damage real data.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import delete, func, select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.inventory import StockMovement  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.warehouse import Warehouse  # noqa: E402
from app.services import stock_service, synthetic_data  # noqa: E402


def main() -> int:
    db = SessionLocal()
    try:
        warehouse = db.scalar(select(Warehouse).where(Warehouse.name == "Main Warehouse"))
        products = {p.sku: p for p in db.scalars(select(Product)).all()}
        missing = [sku for sku in synthetic_data.CONFIG if sku not in products]
        if warehouse is None or missing:
            print("Demo products/warehouse not found. Run  python ../scripts/seed_demo_data.py  first.")
            if missing:
                print("Missing SKUs:", ", ".join(missing))
            return 1

        is_ours = (StockMovement.reference == "SEED") | StockMovement.reference.like("SYNTH-%")
        foreign = db.scalar(select(func.count()).select_from(StockMovement).where(~is_ours | StockMovement.reference.is_(None)))
        if foreign:
            print(f"Refusing to run: {foreign} stock movement(s) were not created by the demo scripts.")
            print("This script only works on a database that holds demo data. Nothing was changed.")
            return 1

        removed = db.execute(delete(StockMovement).where(is_ours)).rowcount
        creator = db.scalar(select(User).where(User.role == "admin").order_by(User.id))

        today = datetime.now(timezone.utc).date()
        events = synthetic_data.generate_history(today)
        for e in events:
            db.add(
                StockMovement(
                    product_id=products[e["sku"]].id,
                    warehouse_id=warehouse.id,
                    movement_type=e["type"],
                    quantity=e["qty"],
                    reference=e["reference"],
                    note="Synthetic demo history - not real data",
                    created_by=creator.id if creator else None,
                    created_at=e["when"],
                )
            )
        db.commit()

        print(f"Removed {removed} earlier demo movement(s); added {len(events)} synthetic movements.")
        for sku in synthetic_data.CONFIG:
            on_hand = stock_service.get_on_hand(db, products[sku].id)
            print(f"  {sku:8} on hand {on_hand:4}  (min {products[sku].min_stock}, target {products[sku].target_stock})")
        print("Done. Open the Dashboard and the Forecast page.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
