from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem
from app.models.supplier import Supplier
from app.models.warehouse import Warehouse
from app.schemas.purchase_order import POCreate, POOut, POItemOut
from app.services import notification_service, stock_service
from app.services.stock_service import StockError


def _populate_po_out(po: PurchaseOrder, db: Session) -> POOut:
    supplier = db.get(Supplier, po.supplier_id)
    warehouse = db.get(Warehouse, po.warehouse_id)
    items_out = []
    for item in po.items:
        prod = db.get(Product, item.product_id)
        items_out.append(
            POItemOut(
                id=item.id,
                product_id=item.product_id,
                product_sku=prod.sku if prod else None,
                product_name=prod.name if prod else None,
                quantity=item.quantity,
                unit_cost=item.unit_cost,
                subtotal=item.subtotal,
            )
        )

    return POOut(
        id=po.id,
        po_number=po.po_number,
        supplier_id=po.supplier_id,
        supplier_name=supplier.name if supplier else "Unknown Big Company",
        warehouse_id=po.warehouse_id,
        warehouse_name=warehouse.name if warehouse else "Unknown Warehouse",
        status=po.status,
        total_amount=po.total_amount,
        expected_delivery_date=po.expected_delivery_date,
        received_at=po.received_at,
        notes=po.notes,
        created_at=po.created_at,
        items=items_out,
    )


def create_po(db: Session, data: POCreate, user_id: int | None = None) -> POOut:
    supplier = db.get(Supplier, data.supplier_id)
    if not supplier or not supplier.is_active:
        raise HTTPException(404, "Supplier / Big Company not found or inactive")

    warehouse = db.get(Warehouse, data.warehouse_id)
    if not warehouse or not warehouse.is_active:
        raise HTTPException(404, "Warehouse not found or inactive")

    year = datetime.now(timezone.utc).year
    count = db.scalar(select(func.count()).select_from(PurchaseOrder)) or 0
    po_number = f"PO-{year}-{count + 1:04d}"

    total_amount = Decimal("0.00")
    po_items = []
    for item_in in data.items:
        product = db.get(Product, item_in.product_id)
        if not product or not product.is_active:
            raise HTTPException(404, f"Product ID {item_in.product_id} not found or inactive")
        if item_in.quantity <= 0:
            raise HTTPException(400, "Quantity must be greater than zero")

        unit_cost = item_in.unit_cost if item_in.unit_cost is not None else Decimal(str(product.cost_price))
        item_subtotal = round(unit_cost * Decimal(item_in.quantity), 2)
        total_amount += item_subtotal

        po_items.append(
            PurchaseOrderItem(
                product_id=product.id,
                quantity=item_in.quantity,
                unit_cost=unit_cost,
                subtotal=item_subtotal,
            )
        )

    po = PurchaseOrder(
        po_number=po_number,
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        status="ORDERED",
        total_amount=total_amount,
        expected_delivery_date=data.expected_delivery_date,
        notes=data.notes,
        created_by=user_id,
        items=po_items,
    )

    db.add(po)
    db.commit()
    db.refresh(po)

    # Automated notification
    notification_service.create_notification(
        db,
        title=f"B2B Order Placed: #{po_number}",
        message=f"Purchase order #{po_number} placed to big company '{supplier.name}' for {len(po_items)} product(s) (Total: ₹{total_amount:,.2f}). Goods expected at {warehouse.name}.",
        category="PROCUREMENT_ORDER",
        link="/suppliers",
        target_role="purchase",
    )

    return _populate_po_out(po, db)


def list_pos(db: Session, status: str | None = None, limit: int = 100) -> list[POOut]:
    stmt = select(PurchaseOrder).order_by(desc(PurchaseOrder.created_at)).limit(limit)
    if status:
        stmt = stmt.where(PurchaseOrder.status == status)
    pos = db.scalars(stmt).all()
    return [_populate_po_out(p, db) for p in pos]


def get_po(db: Session, po_id: int) -> POOut:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(404, "Purchase Order not found")
    return _populate_po_out(po, db)


def receive_po(db: Session, po_id: int, warehouse_id: int | None = None, user_id: int | None = None) -> POOut:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(404, "Purchase Order not found")
    if po.status == "RECEIVED":
        raise HTTPException(400, "Purchase Order has already been received")
    if po.status == "CANCELLED":
        raise HTTPException(400, "Cannot receive a cancelled order")

    target_wid = warehouse_id or po.warehouse_id
    warehouse = db.get(Warehouse, target_wid)
    if not warehouse or not warehouse.is_active:
        raise HTTPException(404, "Target warehouse not found or inactive")

    supplier = db.get(Supplier, po.supplier_id)
    supp_name = supplier.name if supplier else "Big Company"

    # Add items to warehouse stock via append-only ledger
    for item in po.items:
        prod = db.get(Product, item.product_id)
        try:
            stock_service.record_movement(
                db,
                product_id=item.product_id,
                warehouse_id=warehouse.id,
                movement_type="receipt",
                quantity=item.quantity,
                user_id=user_id,
                reference=f"PO-{po.po_number}",
                note=f"Goods received from {supp_name} (PO #{po.po_number}): {item.quantity} x {prod.name if prod else ''}",
            )
        except StockError as exc:
            db.rollback()
            raise HTTPException(400, f"Error receiving {prod.name if prod else 'product'}: {str(exc)}")

    po.status = "RECEIVED"
    po.received_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(po)

    # Automated notification
    notification_service.create_notification(
        db,
        title=f"Goods Received: PO #{po.po_number}",
        message=f"Stock from big company '{supp_name}' received into '{warehouse.name}'. Available inventory updated!",
        category="PROCUREMENT_RECEIVED",
        link="/inventory",
    )

    return _populate_po_out(po, db)
