"""Database glue for demand forecasting, stock projection and risk.

All maths lives in forecast_core.py; this module only loads data and assembles
explainable results. Forecasts are decision support, never guaranteed outcomes.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.inventory import StockMovement
from app.models.product import Product
from app.models.supplier import Supplier
from app.services import forecast_core as fc
from app.services.stock_service import on_hand_map

DEFAULT_LEAD_TIME_DAYS = 7

ASSUMPTIONS = [
    "Demand is taken from outbound 'delivery' stock movements; adjustments are not counted as demand.",
    "Only complete Monday-Sunday weeks are used; the current unfinished week is ignored.",
    "Weeks with no deliveries after the product's first stock movement count as zero demand.",
    "Periods when the product was out of stock are not corrected, so demand may be underestimated.",
    "Incoming purchase receipts are calculated from active B2B purchase orders placed with big companies.",
    "Supplier lead time is the longest lead time among active suppliers (no product-supplier link yet).",
    "Minimum stock is used as the safety stock.",
    "Forecasts are estimates, not guarantees. The ± range is the backtest error of the chosen method.",
]


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    return datetime.fromisoformat(str(value)).date()


def _load_history(db: Session, today: date) -> tuple[dict[int, dict[date, float]], dict[int, date]]:
    """Daily delivered units per product (recent window) and each product's first movement date."""
    since = fc.week_start(today) - timedelta(days=7 * fc.MAX_HISTORY_WEEKS)
    since_dt = datetime.combine(since, time.min, tzinfo=timezone.utc)
    rows = db.execute(
        select(StockMovement.product_id, StockMovement.created_at, StockMovement.quantity).where(
            StockMovement.movement_type == "delivery", StockMovement.created_at >= since_dt
        )
    ).all()
    daily: dict[int, dict[date, float]] = defaultdict(lambda: defaultdict(float))
    for pid, created, qty in rows:
        daily[pid][_as_date(created)] += -qty  # deliveries are stored as negative quantities

    first_rows = db.execute(
        select(StockMovement.product_id, func.min(StockMovement.created_at)).group_by(StockMovement.product_id)
    ).all()
    first = {pid: _as_date(dt) for pid, dt in first_rows if dt is not None}
    return daily, first


def _incoming_receipts(db: Session) -> dict[int, int]:
    """Expected incoming quantities from pending B2B purchase orders placed with big companies."""
    from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem
    try:
        rows = db.execute(
            select(PurchaseOrderItem.product_id, func.sum(PurchaseOrderItem.quantity))
            .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
            .where(PurchaseOrder.status == "ORDERED")
            .group_by(PurchaseOrderItem.product_id)
        ).all()
        return {pid: int(qty or 0) for pid, qty in rows}
    except Exception:
        return {}


def _lead_time(db: Session) -> tuple[int, list[dict]]:
    rows = db.execute(
        select(Supplier.name, Supplier.lead_time_days)
        .where(Supplier.is_active.is_(True))
        .order_by(Supplier.lead_time_days)
    ).all()
    suppliers = [{"name": n, "lead_time_days": int(lt)} for n, lt in rows]
    lead = max((s["lead_time_days"] for s in suppliers), default=DEFAULT_LEAD_TIME_DAYS)
    return lead, suppliers


def _analyse(
    product: Product,
    on_hand: int,
    daily: dict[date, float],
    first_activity: date | None,
    today: date,
    lead_time_days: int,
    suppliers: list[dict],
    horizon: int,
    incoming: float = 0.0,
) -> dict:
    weeks, series = fc.build_weekly_series(daily, first_activity, today)
    forecast = fc.make_forecast(series, fc.PROJECTION_WEEKS)
    has_forecast = forecast["status"] == "ok"

    days_to_min = days_to_zero = lead_demand = None
    projection: list[dict] = []
    periods: list[dict] = []
    if has_forecast:
        weekly = forecast["weekly"]
        if product.min_stock > 0:
            days_to_min = fc.days_until_below(on_hand, product.min_stock, weekly)
        days_to_zero = fc.days_until_below(on_hand, 0, weekly, strict=False)
        lead_demand = fc.demand_over_days(weekly, lead_time_days)
        projected = fc.project_stock(on_hand, weekly)
        projection = [
            {"date": (today + timedelta(days=7 * (k + 1))).isoformat(), "projected_stock": v}
            for k, v in enumerate(projected)
        ]
        periods = [
            {
                "period_start": (today + timedelta(days=7 * k)).isoformat(),
                "units": round(weekly[k], 1),
                "lower": round(forecast["lower"][k], 1),
                "upper": round(forecast["upper"][k], 1),
            }
            for k in range(min(horizon, len(weekly)))
        ]

    risk = fc.classify_risk(on_hand, product.min_stock, days_to_min, days_to_zero, lead_time_days, has_forecast)
    reorder = fc.reorder_advice(on_hand, product.min_stock, product.target_stock, lead_demand, lead_time_days, incoming=incoming)

    def on(days: float | None) -> str | None:
        return (today + timedelta(days=days)).isoformat() if days is not None else None

    forecast_out = {
        "status": forecast["status"],
        "history_weeks": forecast["history_weeks"],
        "is_estimate": True,
        "horizon_weeks": len(periods),
        "periods": periods,
        "metrics": forecast.get("metrics", []),
        "method": forecast.get("method"),
        "method_label": forecast.get("method_label"),
        "min_required_weeks": fc.MIN_HISTORY_WEEKS,
        "note": (
            "Estimate based on past deliveries. The ± range is the backtest error (MAE) of the chosen method."
            if has_forecast
            else f"Not enough history: {forecast['history_weeks']} complete week(s) available, "
            f"{fc.MIN_HISTORY_WEEKS} needed. No forecast is shown."
        ),
    }
    return {
        "product": {
            "id": product.id,
            "sku": product.sku,
            "name": product.name,
            "category": product.category,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "on_hand": on_hand,
        "min_stock": product.min_stock,
        "target_stock": product.target_stock,
        "history": [{"week_start": w.isoformat(), "units": u} for w, u in zip(weeks, series)],
        "forecast": forecast_out,
        "projection": projection,
        "days_to_min": days_to_min,
        "days_to_zero": days_to_zero,
        "projected_min_date": on(days_to_min),
        "projected_stockout_date": on(days_to_zero),
        "risk": risk,
        "reorder": reorder,
        "suppliers": suppliers,
        "assumptions": ASSUMPTIONS,
    }


def product_forecast(db: Session, product_id: int, horizon: int = 8, today: date | None = None) -> dict | None:
    today = today or utc_today()
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        return None
    daily, first = _load_history(db, today)
    lead, suppliers = _lead_time(db)
    balances = on_hand_map(db)
    incoming_map = _incoming_receipts(db)
    return _analyse(
        product,
        balances.get(product.id, 0),
        daily.get(product.id, {}),
        first.get(product.id),
        today,
        lead,
        suppliers,
        horizon,
        incoming=incoming_map.get(product.id, 0),
    )


def risk_overview(db: Session, today: date | None = None) -> dict:
    """Risk level, days until minimum/zero and reorder suggestion for every active product."""
    today = today or utc_today()
    daily, first = _load_history(db, today)
    lead, suppliers = _lead_time(db)
    balances = on_hand_map(db)
    incoming_map = _incoming_receipts(db)
    products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.name)).all()

    items = []
    for p in products:
        a = _analyse(
            p,
            balances.get(p.id, 0),
            daily.get(p.id, {}),
            first.get(p.id),
            today,
            lead,
            suppliers,
            4,
            incoming=incoming_map.get(p.id, 0),
        )
        periods = a["forecast"]["periods"]
        items.append(
            {
                "product_id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "on_hand": a["on_hand"],
                "min_stock": p.min_stock,
                "target_stock": p.target_stock,
                "risk_level": a["risk"]["level"],
                "risk_reasons": a["risk"]["reasons"],
                "days_to_min": a["days_to_min"],
                "days_to_zero": a["days_to_zero"],
                "forecast_status": a["forecast"]["status"],
                "method_label": a["forecast"]["method_label"],
                "forecast_next_4_weeks": round(sum(x["units"] for x in periods), 1) if periods else None,
                "reorder_recommended": a["reorder"]["recommended"],
                "reorder_quantity": a["reorder"]["suggested_quantity"],
                "reorder_basis": a["reorder"]["basis"],
            }
        )
    items.sort(
        key=lambda i: (
            fc.RISK_ORDER[i["risk_level"]],
            i["days_to_min"] if i["days_to_min"] is not None else 10**6,
            i["name"],
        )
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "lead_time_days": lead,
        "suppliers": suppliers,
        "items": items,
    }


def get_ai_briefing(db: Session, product_id: int) -> dict | None:
    """Generate an AI / LLM executive briefing explaining the predictive stock forecast and procurement strategy."""
    from app.services import llm_service
    f_data = product_forecast(db, product_id, horizon=8)
    if not f_data:
        return None
    return llm_service.generate_stock_briefing(f_data)
