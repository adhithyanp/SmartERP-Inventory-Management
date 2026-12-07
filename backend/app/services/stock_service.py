"""Stock business rules.

Rules chosen for this prototype (documented per the project guide):
  * On-hand = sum of signed movement quantities (never an editable field).
  * A delivery (or negative adjustment) that would make a warehouse's stock
    negative is BLOCKED with a clear error (no backorders yet).
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.inventory import StockMovement
from app.models.product import Product
from app.models.warehouse import Warehouse


class StockError(Exception):
    """Raised when a stock operation violates a business rule."""


def get_on_hand(db: Session, product_id: int, warehouse_id: int | None = None) -> int:
    stmt = select(func.coalesce(func.sum(StockMovement.quantity), 0)).where(
        StockMovement.product_id == product_id
    )
    if warehouse_id is not None:
        stmt = stmt.where(StockMovement.warehouse_id == warehouse_id)
    return int(db.scalar(stmt) or 0)


def on_hand_map(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(StockMovement.product_id, func.sum(StockMovement.quantity)).group_by(
            StockMovement.product_id
        )
    ).all()
    return {pid: int(total or 0) for pid, total in rows}


def record_movement(
    db: Session,
    *,
    product_id: int,
    warehouse_id: int,
    movement_type: str,
    quantity: int,
    user_id: int | None,
    reference: str | None = None,
    note: str | None = None,
) -> StockMovement:
    # Lock the product row so concurrent deliveries cannot oversell (PostgreSQL).
    product = db.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None or not product.is_active:
        raise StockError("Product not found or inactive")
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None or not warehouse.is_active:
        raise StockError("Warehouse not found or inactive")

    if movement_type == "receipt":
        if quantity <= 0:
            raise StockError("Receipt quantity must be greater than zero")
        signed = quantity
    elif movement_type == "delivery":
        if quantity <= 0:
            raise StockError("Delivery quantity must be greater than zero")
        signed = -quantity
    elif movement_type == "adjustment":
        if quantity == 0:
            raise StockError("Adjustment quantity cannot be zero")
        signed = quantity
    else:
        raise StockError("Unknown movement type")

    if signed < 0:
        available = get_on_hand(db, product_id, warehouse_id)
        if available + signed < 0:
            raise StockError(f"Insufficient stock: {available} available, {-signed} requested")

    movement = StockMovement(
        product_id=product_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        quantity=signed,
        reference=reference,
        note=note,
        created_by=user_id,
    )
    db.add(movement)
    db.commit()
    db.refresh(movement)
    return movement


def stock_status(on_hand: int, min_stock: int) -> str:
    """healthy | low | out_of_stock  (same threshold rule as low_stock below)."""
    if on_hand <= 0:
        return "out_of_stock"
    if min_stock > 0 and on_hand < min_stock:
        return "low"
    return "healthy"


def low_stock(db: Session) -> list[dict]:
    """Products whose total on-hand is below min_stock.

    suggested_quantity = max(0, target_stock - on_hand)  (see guide section 14).
    """
    balances = on_hand_map(db)
    items = []
    for p in db.scalars(select(Product).where(Product.is_active.is_(True))).all():
        on_hand = balances.get(p.id, 0)
        if p.min_stock > 0 and on_hand < p.min_stock:
            items.append(
                {
                    "product_id": p.id,
                    "sku": p.sku,
                    "name": p.name,
                    "on_hand": on_hand,
                    "min_stock": p.min_stock,
                    "target_stock": p.target_stock,
                    "suggested_quantity": max(0, p.target_stock - on_hand),
                }
            )
    return sorted(items, key=lambda i: i["on_hand"] - i["min_stock"])
