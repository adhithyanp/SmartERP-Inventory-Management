"""API-level tests for charts data, forecasting, risk and the assistant.

History is inserted straight into the ledger with past timestamps (as the synthetic
data script does), because the normal API always stamps movements with 'now'.
"""
from datetime import datetime, time, timedelta, timezone

from app.models.inventory import StockMovement
from app.models.product import Product
from app.models.warehouse import Warehouse
from app.services.forecast_core import week_start


def _utc_today():
    return datetime.now(timezone.utc).date()


def _make_product(db, sku, name, min_stock=10, target_stock=40, category="Laptops"):
    p = Product(sku=sku, name=name, min_stock=min_stock, target_stock=target_stock, category=category)
    db.add(p)
    db.commit()
    return p


def _warehouse(db):
    w = db.query(Warehouse).first()
    if w is None:
        w = Warehouse(name="Main")
        db.add(w)
        db.commit()
    return w


def _add(db, product, warehouse, kind, qty, when):
    db.add(
        StockMovement(
            product_id=product.id,
            warehouse_id=warehouse.id,
            movement_type=kind,
            quantity=qty,
            created_at=when,
        )
    )
    db.commit()


def _history(db, product, opening, weekly_units=7, weeks=12):
    """`opening` units received at the start, then `weekly_units` delivered every Wednesday."""
    w = _warehouse(db)
    start = week_start(_utc_today()) - timedelta(days=7 * weeks)
    _add(db, product, w, "receipt", opening, datetime.combine(start, time(8, 0), tzinfo=timezone.utc))
    for i in range(weeks):
        day = start + timedelta(days=7 * i + 2)
        _add(db, product, w, "delivery", -weekly_units, datetime.combine(day, time(12, 0), tzinfo=timezone.utc))


# ---------------------------------------------------------------- charts data
def test_stock_summary_statuses_and_counts(client, auth, db):
    w = _warehouse(db)
    healthy = _make_product(db, "H-1", "Healthy", 5, 20)
    low = _make_product(db, "L-1", "Low", 10, 30)
    _make_product(db, "O-1", "Out", 5, 20)
    now = datetime.now(timezone.utc)
    _add(db, healthy, w, "receipt", 50, now)
    _add(db, low, w, "receipt", 4, now)
    data = client.get("/api/analytics/stock-summary", headers=auth("sales")).json()
    assert data["status_counts"] == {"healthy": 1, "low": 1, "out_of_stock": 1}
    assert data["total_units"] == 54
    by_sku = {p["sku"]: p for p in data["products"]}
    assert by_sku["L-1"]["shortfall"] == 6 and by_sku["L-1"]["status"] == "low"
    assert by_sku["O-1"]["status"] == "out_of_stock"


def test_stock_summary_category_filter(client, auth, db):
    _make_product(db, "A", "Laptop A", category="Laptops")
    _make_product(db, "B", "Mouse B", category="Accessories")
    data = client.get("/api/analytics/stock-summary?category=Laptops", headers=auth("sales")).json()
    assert [p["sku"] for p in data["products"]] == ["A"]
    assert data["categories"] == ["Accessories", "Laptops"]


def test_movement_trends_match_the_ledger(client, auth, db):
    admin = auth("admin")
    pid = client.post("/api/products", json={"sku": "T-1", "name": "T"}, headers=admin).json()["id"]
    wid = client.post("/api/inventory/warehouses", json={"name": "W"}, headers=admin).json()["id"]
    for kind, qty in (("receipt", 10), ("delivery", 3), ("adjustment", -1)):
        client.post(
            "/api/inventory/movements",
            json={"product_id": pid, "warehouse_id": wid, "movement_type": kind, "quantity": qty},
            headers=admin,
        )
    for bucket in ("day", "week"):
        data = client.get(f"/api/analytics/movement-trends?days=14&bucket={bucket}", headers=admin).json()
        assert data["totals"] == {"receipts": 10, "deliveries": 3, "adjustments": -1}
        assert data["series"][-1]["receipts"] == 10  # today / this week is the last bucket
    # chart totals reconcile with the stock balance: 10 - 3 - 1 = 6
    assert client.get(f"/api/products/{pid}", headers=admin).json()["on_hand"] == 6


def test_movement_trends_validates_parameters(client, auth):
    assert client.get("/api/analytics/movement-trends?days=1", headers=auth("admin")).status_code == 422
    assert client.get("/api/analytics/movement-trends?bucket=year", headers=auth("admin")).status_code == 422


# ---------------------------------------------------------------- forecasting
def test_forecast_constant_demand_and_projection(client, auth, db):
    p = _make_product(db, "F-1", "Forecast Laptop", min_stock=10, target_stock=40)
    _history(db, p, opening=100)  # 100 - 12*7 = 16 on hand
    data = client.get(f"/api/forecast/products/{p.id}?horizon=4", headers=auth("manager")).json()

    assert data["on_hand"] == 16
    assert len(data["history"]) == 12 and all(h["units"] == 7 for h in data["history"])
    f = data["forecast"]
    assert f["status"] == "ok" and f["is_estimate"] is True
    assert f["method"] == "moving_average" and len(f["periods"]) == 4
    assert all(per["units"] == 7 for per in f["periods"])
    assert all(m["mae"] == 0 for m in f["metrics"])
    # 16 on hand, 7/week: reaches minimum 10 after 6 days, zero after 16 days
    assert data["days_to_min"] == 6.0
    assert data["days_to_zero"] == 16.0
    assert data["projection"][0]["projected_stock"] == 9.0
    # default lead time 7 days (no suppliers) -> 16 <= 7 is false, 6 <= 7 + 14 -> medium
    assert data["risk"]["level"] == "medium"
    assert data["reorder"]["basis"] == "forecast" and data["reorder"]["recommended"] is True
    assert data["reorder"]["suggested_quantity"] == 31  # ceil(40 + 7 - 16)
    assert data["assumptions"]


def test_lead_time_comes_from_suppliers(client, auth, db):
    p = _make_product(db, "F-2", "Laptop Two", min_stock=10, target_stock=40)
    _history(db, p, opening=100)
    auth("admin")
    client.post("/api/suppliers", json={"name": "Slow Co", "lead_time_days": 30}, headers=auth("purchase"))
    data = client.get(f"/api/forecast/products/{p.id}", headers=auth("manager")).json()
    assert data["reorder"]["lead_time_days"] == 30
    assert data["risk"]["level"] == "high"  # runs out in 16 days, inside the 30-day lead time
    assert data["suppliers"][0]["name"] == "Slow Co"


def test_insufficient_history_shows_no_forecast(client, auth, db):
    p = _make_product(db, "N-1", "New Product", min_stock=10, target_stock=30)
    _add(db, p, _warehouse(db), "receipt", 20, datetime.now(timezone.utc))
    data = client.get(f"/api/forecast/products/{p.id}", headers=auth("manager")).json()
    assert data["forecast"]["status"] == "insufficient_history"
    assert data["forecast"]["periods"] == [] and data["projection"] == []
    assert data["risk"]["level"] == "unknown"
    assert data["reorder"]["basis"] == "simple_rule"


def test_empty_history_product_does_not_crash(client, auth, db):
    p = _make_product(db, "E-1", "Never moved", min_stock=5, target_stock=20)
    data = client.get(f"/api/forecast/products/{p.id}", headers=auth("manager")).json()
    assert data["on_hand"] == 0 and data["risk"]["level"] == "critical"


def test_forecast_unknown_product_404(client, auth):
    assert client.get("/api/forecast/products/9999", headers=auth("manager")).status_code == 404


def test_risk_list_is_sorted_most_urgent_first(client, auth, db):
    ok = _make_product(db, "OK", "Plenty", min_stock=5, target_stock=20)
    _history(db, ok, opening=500)
    _make_product(db, "ZERO", "Empty shelf", min_stock=5, target_stock=20)
    data = client.get("/api/forecast/risk", headers=auth("purchase")).json()
    assert [i["sku"] for i in data["items"]] == ["ZERO", "OK"]
    assert data["items"][0]["risk_level"] == "critical"
    assert data["items"][1]["risk_level"] == "low"
    assert data["lead_time_days"] == 7


def test_forecast_and_ai_permissions(client, auth, db):
    p = _make_product(db, "P-1", "Perm Laptop")
    for role in ("sales", "accountant"):
        h = auth(role)
        assert client.get("/api/forecast/risk", headers=h).status_code == 403
        assert client.get(f"/api/forecast/products/{p.id}", headers=h).status_code == 403
        assert client.post("/api/ai/ask", json={"question": "what needs attention?"}, headers=h).status_code == 403
    for role in ("admin", "manager", "purchase", "warehouse"):
        h = auth(role)
        assert client.get("/api/forecast/risk", headers=h).status_code == 200
        assert client.post("/api/ai/ask", json={"question": "what needs attention?"}, headers=h).status_code == 200
    assert client.get("/api/forecast/risk").status_code == 401
    assert client.post("/api/ai/ask", json={"question": "hello there"}).status_code == 401


# ---------------------------------------------------------------- assistant
def _ask(client, headers, question):
    res = client.post("/api/ai/ask", json={"question": question}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def test_assistant_attention_explain_forecast(client, auth, db):
    p = _make_product(db, "LAP-9", "Demo Laptop", min_stock=10, target_stock=40)
    _history(db, p, opening=100)
    h = auth("manager")

    attention = _ask(client, h, "Which products need attention this week?")
    assert attention["intent"] == "attention" and "Demo Laptop" in attention["answer"]
    assert "No orders were created" in attention["disclaimer"]

    why = _ask(client, h, "Why is the laptop marked at risk?")
    assert why["intent"] == "explain_product" and "MEDIUM" in why["answer"]
    assert "Reorder" in why["answer"]

    total = _ask(client, h, "Summarise next month's expected demand.")
    assert total["intent"] == "forecast_total" and "28" in total["answer"]  # 4 weeks x 7

    one = _ask(client, h, "What is the forecast demand for LAP-9?")
    assert one["intent"] == "forecast_product" and "estimate" in one["answer"]


def test_assistant_unsupported_and_clarify(client, auth, db):
    _make_product(db, "A-1", "Blue Mouse")
    _make_product(db, "A-2", "Red Mouse")
    h = auth("manager")
    assert _ask(client, h, "Tell me a joke about weather")["intent"] == "unsupported"
    clarify = _ask(client, h, "how much stock of the mouse")
    assert clarify["intent"] == "clarify" and "Blue Mouse" in clarify["answer"]


def test_assistant_never_changes_data(client, auth, db):
    p = _make_product(db, "R-1", "Read Only Laptop")
    _history(db, p, opening=100)
    h = auth("manager")
    before = db.query(StockMovement).count()
    for q in (
        "Please create a purchase order for the laptop",
        "reorder everything now",
        "DROP TABLE products; --",
        "why is the laptop at risk",
    ):
        _ask(client, h, q)
    assert db.query(StockMovement).count() == before
    assert db.query(Product).count() == 1


def test_assistant_validates_input(client, auth):
    h = auth("manager")
    assert client.post("/api/ai/ask", json={"question": ""}, headers=h).status_code == 422
    assert client.post("/api/ai/ask", json={"question": "x" * 501}, headers=h).status_code == 422
