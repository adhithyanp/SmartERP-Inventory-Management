"""Tests for LLM Intelligence & AI Predictive Stock Sourcing module."""
from datetime import datetime, time, timedelta, timezone

from app.models.inventory import StockMovement
from app.models.product import Product
from app.models.supplier import Supplier
from app.models.warehouse import Warehouse
from app.services import llm_service
from app.services.forecast_core import week_start


def _utc_today():
    return datetime.now(timezone.utc).date()


def _setup_product(db, sku="AI-LAP", name="AI Laptop", min_stock=10, target_stock=40):
    p = Product(sku=sku, name=name, min_stock=min_stock, target_stock=target_stock, category="Electronics")
    w = Warehouse(name="AI-Wh")
    s = Supplier(name="Foxconn Logistics (Big Company)", lead_time_days=10)
    db.add_all([p, w, s])
    db.commit()

    # Add 12 weeks of historical deliveries (7 units/week)
    start = week_start(_utc_today()) - timedelta(days=7 * 12)
    db.add(StockMovement(product_id=p.id, warehouse_id=w.id, movement_type="receipt", quantity=100,
                         created_at=datetime.combine(start, time(8, 0), tzinfo=timezone.utc)))
    for i in range(12):
        day = start + timedelta(days=7 * i + 2)
        db.add(StockMovement(product_id=p.id, warehouse_id=w.id, movement_type="delivery", quantity=-7,
                             created_at=datetime.combine(day, time(12, 0), tzinfo=timezone.utc)))
    db.commit()
    return p, w, s


def test_local_expert_briefing_generation(db):
    """Verifies that the LLM engine generates a complete, structured briefing without external API keys."""
    p, _, _ = _setup_product(db)
    from app.services import forecast_service

    f_data = forecast_service.product_forecast(db, p.id, horizon=8)
    assert f_data is not None

    briefing = llm_service.generate_stock_briefing(f_data)
    assert briefing["provider"]
    assert len(briefing["headline"]) > 10
    assert len(briefing["demand_analysis"]) > 10
    assert len(briefing["depletion_timeline"]) > 10
    assert len(briefing["procurement_advice"]) > 10
    assert len(briefing["risk_mitigation"]) > 10
    assert "key_metrics" in briefing


def test_ai_briefing_api_endpoint(client, auth, db):
    """GET /api/forecast/products/{id}/ai-briefing returns the executive LLM briefing."""
    p, _, _ = _setup_product(db)
    manager = auth("manager")

    res = client.get(f"/api/forecast/products/{p.id}/ai-briefing", headers=manager)
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["provider"]
    assert "headline" in data
    assert "demand_analysis" in data
    assert "procurement_advice" in data


def test_ai_briefing_requires_roles(client, auth, db):
    """Sales/Accountant roles should not access forecast/AI briefing."""
    p, _, _ = _setup_product(db)
    sales = auth("sales")

    res = client.get(f"/api/forecast/products/{p.id}/ai-briefing", headers=sales)
    assert res.status_code == 403


def test_assistant_uses_llm_briefing_for_explanation(client, auth, db):
    """Asking 'Why is the laptop marked high risk?' in the assistant returns the AI executive synthesis."""
    p, _, _ = _setup_product(db)
    manager = auth("manager")

    res = client.post("/api/ai/ask", json={"question": "Why is the AI Laptop at risk?"}, headers=manager)
    assert res.status_code == 200
    data = res.json()
    assert "AI Executive Briefing" in data["answer"]
    assert "Demand Dynamics" in data["answer"]
