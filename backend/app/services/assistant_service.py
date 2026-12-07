"""Rule-based inventory assistant.

It understands a fixed set of question types and answers ONLY by calling the approved
analytics functions (stock summary, forecast, risk). It never writes SQL, never
creates orders, and the API route role-checks the caller before reaching this code.

The intent routing is deliberately simple and transparent. An LLM could later be
placed in front of `answer()` to phrase the same structured results, but the numbers
must keep coming from these services.
"""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.services import analytics_service, forecast_core, forecast_service

EXAMPLES = [
    "Which products need attention this week?",
    "Why is the laptop marked high risk?",
    "Summarise next month's expected demand.",
    "Show recent customer orders and payment status.",
    "What purchase orders are placed with big companies?",
    "How much sales revenue and GST have we collected?",
    "Give me a stock overview.",
]
DISCLAIMER = (
    "Figures are calculated from SmartERP records; forecasts are estimates. "
    "No orders were created - purchasing actions need human approval."
)
_STOP = {"demo", "the", "and", "for", "with", "pcs"}
_LEVEL_TEXT = {"critical": "CRITICAL", "high": "HIGH", "medium": "MEDIUM", "low": "low", "unknown": "unknown"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if len(t) >= 3 and t not in _STOP}


def find_products(question: str, products: list[Product]) -> list[Product]:
    """Products best matching words in the question (SKU counts most). May return several on a tie."""
    q = question.lower()
    q_tokens = _tokens(question)
    scored = []
    for p in products:
        score = len(_tokens(p.name) & q_tokens) + (3 if p.sku.lower() in q else 0)
        if score > 0:
            scored.append((score, p))
    if not scored:
        return []
    best = max(s for s, _ in scored)
    return [p for s, p in scored if s == best]


def detect_intent(question: str, has_product: bool) -> str:
    q = question.lower()

    def has(*words: str) -> bool:
        # match at the start of a word, so "low" does not fire on "follow" but "need" matches "needs"
        return any(re.search(rf"\b{re.escape(w)}", q) for w in words)

    if has("customer order", "sales order", "pending order", "unpaid order", "order status", "orders from customer"):
        return "customer_orders"
    if has("big compan", "b2b", "purchase order", "supplier order", "procurement", "ordered to"):
        return "procurement_orders"
    if has("revenue", "sales", "gst", "tax", "bill", "invoice", "delivery charge"):
        return "sales_summary"
    if has("why", "explain", "reason") and has_product:
        return "explain_product"
    if has("forecast", "demand", "expected", "next month", "next week", "predict"):
        return "forecast_product" if has_product else "forecast_total"
    if has("attention", "risk", "reorder", "re-order", "low", "running out", "shortage",
           "restock", "urgent", "stockout", "stock-out", "need"):
        return "attention"
    if has_product:
        return "stock_product"
    if has("overview", "summary", "summarise", "summarize", "status", "how many", "total"):
        return "overview"
    return "unsupported"


def _fmt_days(days: float | None) -> str:
    return "not within the 12-week horizon" if days is None else f"about {days:g} days"


def answer(db: Session, question: str) -> dict:
    products = db.scalars(select(Product).where(Product.is_active.is_(True))).all()
    matches = find_products(question, products)
    if len(matches) > 1:
        names = ", ".join(f"{p.name} ({p.sku})" for p in matches[:5])
        return _result(
            "clarify",
            f"Several products match your question: {names}. Please mention the product name or SKU more specifically.",
            [],
            [],
        )
    product = matches[0] if matches else None
    intent = detect_intent(question, product is not None)

    if intent == "explain_product":
        return _explain(db, product)
    if intent == "customer_orders":
        return _customer_orders(db)
    if intent == "procurement_orders":
        return _procurement_orders(db)
    if intent == "sales_summary":
        return _sales_summary(db)
    if intent == "forecast_product":
        return _forecast_product(db, product)
    if intent == "forecast_total":
        return _forecast_total(db)
    if intent == "attention":
        return _attention(db)
    if intent == "stock_product":
        return _stock_product(db, product)
    if intent == "overview":
        return _overview(db)
    return _result(
        "unsupported",
        "I can only answer questions about stock levels, risk, demand forecasts and reorder suggestions "
        "using SmartERP data. Try one of these:\n- " + "\n- ".join(EXAMPLES),
        [],
        [],
    )


def _result(intent: str, text: str, items: list, sources: list[str]) -> dict:
    return {"intent": intent, "answer": text, "items": items, "sources": sources, "disclaimer": DISCLAIMER}


def _attention(db: Session) -> dict:
    data = forecast_service.risk_overview(db)
    flagged = [i for i in data["items"] if i["risk_level"] in ("critical", "high", "medium")]
    if not flagged:
        return _result(
            "attention",
            "No products currently need attention: none is below minimum stock or projected to fall below it soon.",
            [],
            ["forecast_service.risk_overview"],
        )
    lines = [f"{len(flagged)} product(s) need attention (lead time used: {data['lead_time_days']} days):"]
    for i in flagged[:8]:
        extra = f"; suggested order {i['reorder_quantity']} units" if i["reorder_recommended"] else ""
        lines.append(
            f"- {i['name']} ({i['sku']}): {_LEVEL_TEXT[i['risk_level']]} risk. "
            f"On hand {i['on_hand']}, minimum {i['min_stock']}. {i['risk_reasons'][0]}{extra}"
        )
    return _result("attention", "\n".join(lines), flagged[:8], ["forecast_service.risk_overview"])


def _explain(db: Session, product: Product) -> dict:
    a = forecast_service.product_forecast(db, product.id)
    briefing = forecast_service.get_ai_briefing(db, product.id)
    f, r, ro = a["forecast"], a["risk"], a["reorder"]

    if briefing:
        lines = [
            f"🤖 AI Executive Briefing ({briefing.get('provider', 'SmartERP Copilot')}):",
            f"• {briefing.get('headline', '')}",
            "",
            f"📊 Demand Dynamics: {briefing.get('demand_analysis', '')}",
            f"⏳ Timeline: {briefing.get('depletion_timeline', '')}",
            f"🛒 Procurement Strategy: {briefing.get('procurement_advice', '')}",
            f"🛡️ Risk Mitigation: {briefing.get('risk_mitigation', '')}",
        ]
        return _result("explain_product", "\n".join(lines), [a["risk"]], ["forecast_service.product_forecast", "llm_service"])

    lines = [
        f"{product.name} ({product.sku}) is rated {_LEVEL_TEXT[r['level']]} risk.",
        *[f"- {reason}" for reason in r["reasons"]],
        f"Stock now: {a['on_hand']} on hand, minimum {product.min_stock}, target {product.target_stock}.",
    ]
    if f["status"] == "ok":
        best = next(m for m in f["metrics"] if m["method"] == f["method"])
        lines.append(
            f"Forecast method: {f['method_label']} (backtest error {best['mae']} units/week MAE). "
            f"Projected to fall below minimum in {_fmt_days(a['days_to_min'])} and reach zero in "
            f"{_fmt_days(a['days_to_zero'])}."
        )
    else:
        lines.append(f["note"])
    lines.append(f"Reorder: {ro['explanation']}")
    return _result("explain_product", "\n".join(lines), [a["risk"]], ["forecast_service.product_forecast"])


def _forecast_product(db: Session, product: Product) -> dict:
    a = forecast_service.product_forecast(db, product.id, horizon=4)
    f = a["forecast"]
    if f["status"] != "ok":
        return _result("forecast_product", f"{product.name}: {f['note']}", [], ["forecast_service.product_forecast"])
    total = round(sum(p["units"] for p in f["periods"]), 1)
    lines = [
        f"Estimated demand for {product.name} over the next 4 weeks: about {total} units "
        f"(method: {f['method_label']}; this is an estimate, not a guarantee).",
        *[f"- week of {p['period_start']}: {p['units']} (range {p['lower']}-{p['upper']})" for p in f["periods"]],
    ]
    return _result("forecast_product", "\n".join(lines), f["periods"], ["forecast_service.product_forecast"])


def _forecast_total(db: Session) -> dict:
    data = forecast_service.risk_overview(db)
    with_fc = [i for i in data["items"] if i["forecast_next_4_weeks"] is not None]
    missing = len(data["items"]) - len(with_fc)
    if not with_fc:
        return _result(
            "forecast_total",
            "There is not enough sales history for any product yet, so no demand forecast can be shown. "
            f"At least {forecast_core.MIN_HISTORY_WEEKS} complete weeks of deliveries are needed per product.",
            [],
            ["forecast_service.risk_overview"],
        )
    total = round(sum(i["forecast_next_4_weeks"] for i in with_fc), 1)
    top = sorted(with_fc, key=lambda i: i["forecast_next_4_weeks"], reverse=True)[:5]
    lines = [f"Estimated total demand over the next 4 weeks: about {total} units across {len(with_fc)} product(s)."]
    lines += [f"- {i['name']}: about {i['forecast_next_4_weeks']} units ({i['method_label']})" for i in top]
    if missing:
        lines.append(f"{missing} product(s) were left out because they do not have enough history yet.")
    return _result("forecast_total", "\n".join(lines), top, ["forecast_service.risk_overview"])


def _stock_product(db: Session, product: Product) -> dict:
    a = forecast_service.product_forecast(db, product.id, horizon=4)
    text = (
        f"{product.name} ({product.sku}): {a['on_hand']} on hand, minimum {product.min_stock}, "
        f"target {product.target_stock}. Risk: {_LEVEL_TEXT[a['risk']['level']]}."
    )
    return _result("stock_product", text, [], ["forecast_service.product_forecast"])


def _overview(db: Session) -> dict:
    s = analytics_service.stock_summary(db)
    c = s["status_counts"]
    text = (
        f"{len(s['products'])} active products with {s['total_units']} units in stock: "
        f"{c['healthy']} healthy, {c['low']} low, {c['out_of_stock']} out of stock."
    )
    return _result("overview", text, [], ["analytics_service.stock_summary"])


def _customer_orders(db: Session) -> dict:
    from app.models.customer import Customer
    from app.models.order import Order
    orders = db.scalars(select(Order).order_by(Order.id.desc()).limit(6)).all()
    if not orders:
        return _result("customer_orders", "There are no customer orders in the system yet.", [], ["order_service"])
    pending = sum(1 for o in orders if o.status == "PENDING_PAYMENT")
    confirmed = sum(1 for o in orders if o.status == "PAID_CONFIRMED")
    shipped = sum(1 for o in orders if o.status == "SHIPPED")
    lines = [
        f"Customer Orders Status ({len(orders)} recent): {pending} pending confirmation, {confirmed} paid & ready to ship, {shipped} shipped."
    ]
    for o in orders:
        cust = db.get(Customer, o.customer_id)
        lines.append(f"- #{o.order_number}: {cust.name if cust else 'Customer'} | ₹{o.grand_total:,.2f} | Status: {o.status} ({o.payment_status})")
    return _result("customer_orders", "\n".join(lines), [], ["order_service"])


def _procurement_orders(db: Session) -> dict:
    from app.models.purchase_order import PurchaseOrder
    from app.models.supplier import Supplier
    pos = db.scalars(select(PurchaseOrder).order_by(PurchaseOrder.id.desc()).limit(6)).all()
    if not pos:
        return _result("procurement_orders", "No B2B purchase orders placed with big companies yet.", [], ["procurement_service"])
    ordered = sum(1 for p in pos if p.status == "ORDERED")
    received = sum(1 for p in pos if p.status == "RECEIVED")
    lines = [f"B2B Big Company Orders ({len(pos)} recent): {ordered} in transit, {received} received into warehouse."]
    for p in pos:
        supp = db.get(Supplier, p.supplier_id)
        lines.append(f"- #{p.po_number}: {supp.name if supp else 'Big Company'} | ₹{p.total_amount:,.2f} | Status: {p.status}")
    return _result("procurement_orders", "\n".join(lines), [], ["procurement_service"])


def _sales_summary(db: Session) -> dict:
    from sqlalchemy import func
    from app.models.order import Order
    row = db.execute(
        select(
            func.count(Order.id),
            func.coalesce(func.sum(Order.subtotal), 0),
            func.coalesce(func.sum(Order.tax_amount), 0),
            func.coalesce(func.sum(Order.delivery_charge), 0),
            func.coalesce(func.sum(Order.grand_total), 0),
        ).where(Order.status != "CANCELLED")
    ).first()
    count, subtotal, tax, delivery, grand = row
    lines = [
        "Sales, Billing & GST Summary:",
        f"- Total Orders: {count}",
        f"- Taxable Subtotal: ₹{subtotal:,.2f}",
        f"- GST Collected (18%): ₹{tax:,.2f} (CGST 9%: ₹{tax/2:,.2f}, SGST 9%: ₹{tax/2:,.2f})",
        f"- Delivery Charges: ₹{delivery:,.2f}",
        f"- Total Revenue: ₹{grand:,.2f}",
    ]
    return _result("sales_summary", "\n".join(lines), [], ["order_service"])

