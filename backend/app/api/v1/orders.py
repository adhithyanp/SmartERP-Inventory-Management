from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.permissions import ALL_ROLES, INVENTORY_WRITE, SUPPLIER_WRITE
from app.db.session import get_db
from app.models.user import User
from app.schemas.order import OrderConfirmPayment, OrderCreate, OrderOut, OrderShipRequest
from app.services import order_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=list[OrderOut])
def list_orders(
    status: str | None = None,
    customer_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List customer orders with optional filters by status or customer."""
    return order_service.list_orders(db, status=status, customer_id=customer_id, limit=limit)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Get full details of a customer order, including itemized bill, GST tax breakdown and status."""
    return order_service.get_order(db, order_id)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    data: OrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Customer places an order.

    Calculates item pricing, GST breakdown (CGST + SGST), delivery charge,
    creates the order bill, and automatically notifies suppliers/managers.
    """
    return order_service.create_order(db, data, user_id=user.id)


@router.post("/{order_id}/confirm-payment", response_model=OrderOut)
def confirm_order_payment(
    order_id: int,
    data: OrderConfirmPayment,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*SUPPLIER_WRITE)),
):
    """Supplier / purchase manager verifies payment and confirms the customer order.

    Notifies the warehouse/inventory fulfillment team that the order is ready to ship.
    """
    return order_service.confirm_payment(db, order_id, notes=data.notes)


@router.post("/{order_id}/ship", response_model=OrderOut)
def ship_order(
    order_id: int,
    data: OrderShipRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*INVENTORY_WRITE, *SUPPLIER_WRITE)),
):
    """Supplier notifies inventory to ship the product.

    Deducts product quantities directly from the append-only stock ledger for the specified warehouse.
    """
    return order_service.ship_order(db, order_id, warehouse_id=data.warehouse_id, user_id=user.id)
