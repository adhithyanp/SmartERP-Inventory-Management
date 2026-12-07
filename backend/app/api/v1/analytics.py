from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.customer import Customer
from app.models.inventory import StockMovement
from app.models.product import Product
from app.models.supplier import Supplier
from app.models.user import User
from app.services import analytics_service, stock_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _count(db: Session, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model).where(model.is_active.is_(True))) or 0)


@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Dashboard KPIs, calculated from source records (not stored numbers)."""
    balances = stock_service.on_hand_map(db)
    return {
        "customers": _count(db, Customer),
        "suppliers": _count(db, Supplier),
        "products": _count(db, Product),
        "total_units_in_stock": sum(balances.values()),
        "low_stock_count": len(stock_service.low_stock(db)),
        "stock_movements": int(db.scalar(select(func.count()).select_from(StockMovement)) or 0),
    }


@router.get("/stock-summary")
def stock_summary(
    category: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Per-product balance + status (healthy / low / out_of_stock) for the dashboard charts."""
    return analytics_service.stock_summary(db, category)


@router.get("/movement-trends")
def movement_trends(
    days: int = Query(90, ge=7, le=365),
    bucket: Literal["day", "week"] = "week",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Receipts and deliveries grouped by day or week over the last `days` days."""
    return analytics_service.movement_trends(db, days, bucket)
