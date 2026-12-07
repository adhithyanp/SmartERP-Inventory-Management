from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.permissions import INVENTORY_WRITE
from app.db.session import get_db
from app.models.inventory import StockMovement
from app.models.user import User
from app.models.warehouse import Warehouse
from app.schemas.inventory import (
    LowStockItem,
    MovementCreate,
    MovementOut,
    WarehouseCreate,
    WarehouseOut,
)
from app.services import stock_service
from app.services.stock_service import StockError

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/warehouses", response_model=list[WarehouseOut])
def list_warehouses(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()


@router.post("/warehouses", response_model=WarehouseOut, status_code=status.HTTP_201_CREATED)
def create_warehouse(
    data: WarehouseCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*INVENTORY_WRITE)),
):
    if db.scalar(select(Warehouse).where(Warehouse.name == data.name)):
        raise HTTPException(409, "A warehouse with this name already exists")
    warehouse = Warehouse(**data.model_dump())
    db.add(warehouse)
    db.commit()
    db.refresh(warehouse)
    return warehouse


@router.get("/movements", response_model=list[MovementOut])
def list_movements(
    product_id: int | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(StockMovement)
    if product_id is not None:
        stmt = stmt.where(StockMovement.product_id == product_id)
    stmt = stmt.order_by(StockMovement.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.post("/movements", response_model=MovementOut, status_code=status.HTTP_201_CREATED)
def create_movement(
    data: MovementCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*INVENTORY_WRITE)),
):
    try:
        return stock_service.record_movement(db, user_id=user.id, **data.model_dump())
    except StockError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/low-stock", response_model=list[LowStockItem])
def low_stock(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return stock_service.low_stock(db)
