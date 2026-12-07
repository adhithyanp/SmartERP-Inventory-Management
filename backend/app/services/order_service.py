from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.warehouse import Warehouse
from app.schemas.order import OrderCreate, OrderOut, OrderItemOut
from app.services import notification_service, stock_service
from app.services.stock_service import StockError


def _populate_order_out(order: Order, db: Session) -> OrderOut:
    customer = db.get(Customer, order.customer_id)
    items_out = []
    for item in order.items:
        prod = db.get(Product, item.product_id)
        items_out.append(
            OrderItemOut(
                id=item.id,
                product_id=item.product_id,
                product_sku=prod.sku if prod else None,
                product_name=prod.name if prod else None,
                quantity=item.quantity,
                unit_price=item.unit_price,
                subtotal=item.subtotal,
            )
        )

    # Calculate 50-50 split for CGST and SGST
    cgst = round(order.tax_amount / Decimal("2.0"), 2)
    sgst = order.tax_amount - cgst

    return OrderOut(
        id=order.id,
        order_number=order.order_number,
        customer_id=order.customer_id,
        customer_name=customer.name if customer else "Unknown Customer",
        customer_email=customer.email if customer else None,
        customer_phone=customer.phone if customer else None,
        status=order.status,
        payment_status=order.payment_status,
        payment_method=order.payment_method,
        subtotal=order.subtotal,
        tax_rate=order.tax_rate,
        tax_amount=order.tax_amount,
        cgst_amount=cgst,
        sgst_amount=sgst,
        delivery_charge=order.delivery_charge,
        grand_total=order.grand_total,
        shipping_address=order.shipping_address or (customer.address if customer else None),
        notes=order.notes,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=items_out,
    )


def create_order(db: Session, data: OrderCreate, user_id: int | None = None) -> OrderOut:
    customer = db.get(Customer, data.customer_id)
    if not customer or not customer.is_active:
        raise HTTPException(404, "Customer not found or inactive")

    # Generate sequential order number SO-YYYY-XXXX
    year = datetime.now(timezone.utc).year
    count = db.scalar(select(func.count()).select_from(Order)) or 0
    order_number = f"SO-{year}-{count + 1:04d}"

    # Calculate item pricing and total
    subtotal = Decimal("0.00")
    order_items = []
    for item_in in data.items:
        product = db.get(Product, item_in.product_id)
        if not product or not product.is_active:
            raise HTTPException(404, f"Product ID {item_in.product_id} not found or inactive")
        if item_in.quantity <= 0:
            raise HTTPException(400, "Item quantity must be greater than zero")

        unit_price = Decimal(str(product.sale_price))
        item_subtotal = round(unit_price * Decimal(item_in.quantity), 2)
        subtotal += item_subtotal

        order_items.append(
            OrderItem(
                product_id=product.id,
                quantity=item_in.quantity,
                unit_price=unit_price,
                subtotal=item_subtotal,
            )
        )

    tax_rate = Decimal(str(data.tax_rate))
    tax_amount = round(subtotal * (tax_rate / Decimal("100.0")), 2)
    delivery_charge = Decimal(str(data.delivery_charge))
    grand_total = subtotal + tax_amount + delivery_charge

    order = Order(
        order_number=order_number,
        customer_id=customer.id,
        status="PENDING_PAYMENT",
        payment_status="UNPAID",
        payment_method=data.payment_method,
        subtotal=subtotal,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        delivery_charge=delivery_charge,
        grand_total=grand_total,
        shipping_address=data.shipping_address or customer.address,
        notes=data.notes,
        created_by=user_id,
        items=order_items,
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    # Automated notification for supplier / manager
    notification_service.create_notification(
        db,
        title=f"New Order #{order_number} from {customer.name}",
        message=f"Customer '{customer.name}' placed Order #{order_number} for {len(order_items)} item(s) totaling ₹{grand_total:,.2f}. Please check payment and confirm order.",
        category="CUSTOMER_ORDER",
        link="/suppliers",
        target_role="purchase",
    )

    return _populate_order_out(order, db)


def list_orders(
    db: Session,
    status: str | None = None,
    customer_id: int | None = None,
    limit: int = 100,
) -> list[OrderOut]:
    stmt = select(Order).order_by(desc(Order.created_at)).limit(limit)
    if status:
        stmt = stmt.where(Order.status == status)
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)

    orders = db.scalars(stmt).all()
    return [_populate_order_out(o, db) for o in orders]


def get_order(db: Session, order_id: int) -> OrderOut:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    return _populate_order_out(order, db)


def confirm_payment(db: Session, order_id: int, notes: str | None = None) -> OrderOut:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status == "CANCELLED":
        raise HTTPException(400, "Cannot confirm a cancelled order")

    order.payment_status = "PAID"
    order.status = "PAID_CONFIRMED"
    if notes:
        order.notes = f"{order.notes or ''}\n[Payment Confirmed]: {notes}".strip()

    db.commit()
    db.refresh(order)

    customer = db.get(Customer, order.customer_id)
    # Notify inventory / warehouse to ship
    notification_service.create_notification(
        db,
        title=f"Order #{order.order_number} Payment Confirmed",
        message=f"Supplier confirmed payment of ₹{order.grand_total:,.2f} for Order #{order.order_number} ({customer.name if customer else ''}). Inventory team is notified to dispatch and ship.",
        category="PAYMENT_CONFIRMED",
        link="/suppliers",
        target_role="warehouse",
    )

    return _populate_order_out(order, db)


def ship_order(db: Session, order_id: int, warehouse_id: int, user_id: int | None = None) -> OrderOut:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status == "SHIPPED":
        raise HTTPException(400, "Order has already been shipped")
    if order.status == "CANCELLED":
        raise HTTPException(400, "Cannot ship a cancelled order")

    warehouse = db.get(Warehouse, warehouse_id)
    if not warehouse or not warehouse.is_active:
        raise HTTPException(404, "Warehouse not found or inactive")

    customer = db.get(Customer, order.customer_id)
    cust_name = customer.name if customer else "Customer"

    # Reduce stock for each item from the ledger
    for item in order.items:
        prod = db.get(Product, item.product_id)
        try:
            stock_service.record_movement(
                db,
                product_id=item.product_id,
                warehouse_id=warehouse.id,
                movement_type="delivery",
                quantity=item.quantity,
                user_id=user_id,
                reference=f"ORDER-{order.order_number}",
                note=f"Shipped Order #{order.order_number} to {cust_name}: {item.quantity} x {prod.name if prod else ''}",
            )
        except StockError as exc:
            db.rollback()
            raise HTTPException(400, f"Cannot ship {prod.name if prod else 'product'}: {str(exc)}")

    order.status = "SHIPPED"
    db.commit()
    db.refresh(order)

    # Automated notification
    notification_service.create_notification(
        db,
        title=f"Order #{order.order_number} Shipped & Dispatched",
        message=f"Products for Order #{order.order_number} have been shipped from '{warehouse.name}'. Inventory on-hand stock has been safely reduced.",
        category="STOCK_SHIPPED",
        link="/inventory",
    )

    return _populate_order_out(order, db)
