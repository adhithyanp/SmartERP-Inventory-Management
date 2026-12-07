from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.permissions import SUPPLIER_WRITE, INVENTORY_WRITE
from app.db.session import get_db
from app.models.user import User
from app.schemas.purchase_order import POCreate, POOut, POReceiveRequest
from app.services import procurement_service

router = APIRouter(prefix="/procurement", tags=["procurement"])


@router.get("/orders", response_model=list[POOut])
def list_purchase_orders(
    status: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*SUPPLIER_WRITE, *INVENTORY_WRITE)),
):
    """List purchase orders placed with big companies/manufacturers."""
    return procurement_service.list_pos(db, status=status, limit=limit)


@router.get("/orders/{po_id}", response_model=POOut)
def get_purchase_order(
    po_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*SUPPLIER_WRITE, *INVENTORY_WRITE)),
):
    """Get details of a purchase order."""
    return procurement_service.get_po(db, po_id)


@router.post("/orders", response_model=POOut, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    data: POCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*SUPPLIER_WRITE)),
):
    """Place a B2B purchase order to Big Companies / Primary Suppliers."""
    return procurement_service.create_po(db, data, user_id=user.id)


@router.post("/orders/{po_id}/receive", response_model=POOut)
def receive_purchase_order(
    po_id: int,
    data: POReceiveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*INVENTORY_WRITE, *SUPPLIER_WRITE)),
):
    """Receive goods from big company into warehouse.

    Automatically creates receipt stock movements in the ledger to increment available inventory.
    """
    return procurement_service.receive_po(db, po_id, warehouse_id=data.warehouse_id, user_id=user.id)
