from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.permissions import FORECAST_READ
from app.db.session import get_db
from app.models.user import User
from app.services import forecast_service

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("/risk")
def risk(db: Session = Depends(get_db), _: User = Depends(require_roles(*FORECAST_READ))):
    """Stockout / low-stock risk for every active product, most urgent first."""
    return forecast_service.risk_overview(db)


@router.get("/products/{product_id}")
def product_forecast(
    product_id: int,
    horizon: int = Query(8, ge=1, le=12, description="Forecast weeks to return"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*FORECAST_READ)),
):
    """Weekly demand history, forecast with method/metrics, projected stock, risk and reorder advice."""
    result = forecast_service.product_forecast(db, product_id, horizon)
    if result is None:
        raise HTTPException(404, "Product not found")
    return result


@router.get("/products/{product_id}/ai-briefing")
def product_ai_briefing(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*FORECAST_READ)),
):
    """AI / LLM Executive Briefing explaining forecast trends, stockout risk, and supplier procurement strategy."""
    briefing = forecast_service.get_ai_briefing(db, product_id)
    if briefing is None:
        raise HTTPException(404, "Product not found")
    return briefing
