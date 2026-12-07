"""Inventory reporting for the dashboard charts.

Everything is calculated from the product table and the append-only stock ledger;
nothing here stores or edits a stock total.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import StockMovement
from app.models.product import Product
from app.services.forecast_core import week_start
from app.services.stock_service import on_hand_map, stock_status


def stock_summary(db: Session, category: str | None = None) -> dict:
    """Current balance and status (healthy / low / out_of_stock) for each active product."""
    balances = on_hand_map(db)
    stmt = select(Product).where(Product.is_active.is_(True))
    all_products = db.scalars(stmt.order_by(Product.name)).all()
    categories = sorted({p.category for p in all_products if p.category})
    products = [p for p in all_products if category is None or p.category == category]

    counts = {"healthy": 0, "low": 0, "out_of_stock": 0}
    rows = []
    for p in products:
        on_hand = balances.get(p.id, 0)
        status = stock_status(on_hand, p.min_stock)
        counts[status] += 1
        rows.append(
            {
                "product_id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "on_hand": on_hand,
                "min_stock": p.min_stock,
                "target_stock": p.target_stock,
                "status": status,
                "shortfall": max(0, p.min_stock - on_hand) if p.min_stock > 0 else 0,
            }
        )
    return {
        "products": rows,
        "status_counts": counts,
        "categories": categories,
        "total_units": sum(r["on_hand"] for r in rows),
    }


def movement_trends(db: Session, days: int = 90, bucket: str = "week", today: date | None = None) -> dict:
    """Receipts and deliveries grouped by day or week (empty periods are zero-filled).

    receipts    = units received
    deliveries  = units delivered out (shown as a positive number)
    adjustments = net of all adjustments (can be negative)
    """
    today = today or datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    step = 7 if bucket == "week" else 1
    if bucket == "week":
        start = week_start(start)

    since = datetime.combine(start, time.min, tzinfo=timezone.utc)
    rows = db.execute(
        select(StockMovement.created_at, StockMovement.movement_type, StockMovement.quantity).where(
            StockMovement.created_at >= since
        )
    ).all()

    agg: dict[date, dict[str, int]] = defaultdict(lambda: {"receipts": 0, "deliveries": 0, "adjustments": 0})
    for created, kind, qty in rows:
        d = created.date() if isinstance(created, datetime) else datetime.fromisoformat(str(created)).date()
        key = week_start(d) if bucket == "week" else d
        if kind == "receipt":
            agg[key]["receipts"] += qty
        elif kind == "delivery":
            agg[key]["deliveries"] += -qty
        else:
            agg[key]["adjustments"] += qty

    series = []
    d = start
    while d <= today:
        a = agg.get(d, {"receipts": 0, "deliveries": 0, "adjustments": 0})
        series.append({"period": d.isoformat(), **a})
        d += timedelta(days=step)

    totals = {
        "receipts": sum(s["receipts"] for s in series),
        "deliveries": sum(s["deliveries"] for s in series),
        "adjustments": sum(s["adjustments"] for s in series),
    }
    return {"bucket": bucket, "days": days, "from": start.isoformat(), "to": today.isoformat(), "series": series, "totals": totals}
