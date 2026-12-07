"""Integration tests for Customer Orders, GST billing, automated notifications,
supplier confirmation, inventory shipment deduction, and Big Company B2B procurement.
"""
from decimal import Decimal


def _setup_master_data(client, auth):
    admin = auth("admin")
    # 1. Customer
    cust = client.post(
        "/api/customers",
        json={"name": "Acme Retail", "email": "acme@example.com", "phone": "9876543210", "address": "123 Market St"},
        headers=admin,
    ).json()

    # 2. Product
    prod = client.post(
        "/api/products",
        json={"sku": "LAP-TOP", "name": "Business Laptop", "cost_price": 500, "sale_price": 800, "min_stock": 5, "target_stock": 20},
        headers=admin,
    ).json()

    # 3. Warehouse
    wh = client.post(
        "/api/inventory/warehouses",
        json={"name": "Central Hub", "location": "Sector 4"},
        headers=admin,
    ).json()

    # 4. Big Company Supplier
    supp = client.post(
        "/api/suppliers",
        json={"name": "Dell Global Logistics (Big Company)", "email": "b2b@dell.com", "lead_time_days": 10},
        headers=admin,
    ).json()

    return cust, prod, wh, supp


def test_customer_order_creation_and_gst_bill(client, auth):
    """Customer places order; bill is generated with GST (18%) and delivery charge."""
    cust, prod, _, _ = _setup_master_data(client, auth)
    user_header = auth("sales")

    payload = {
        "customer_id": cust["id"],
        "items": [{"product_id": prod["id"], "quantity": 2}],
        "payment_method": "UPI / Net Banking",
        "delivery_charge": 150.0,
        "tax_rate": 18.0,
        "shipping_address": "456 Delivery Ave",
        "notes": "Handle with care",
    }

    res = client.post("/api/orders", json=payload, headers=user_header)
    assert res.status_code == 201, res.text
    order = res.json()

    assert order["order_number"].startswith("SO-")
    assert order["status"] == "PENDING_PAYMENT"
    assert order["payment_status"] == "UNPAID"

    # Subtotal: 2 x 800 = 1600.00
    assert float(order["subtotal"]) == 1600.0
    # GST 18%: 1600 * 0.18 = 288.00 (CGST: 144, SGST: 144)
    assert float(order["tax_amount"]) == 288.0
    assert float(order["cgst_amount"]) == 144.0
    assert float(order["sgst_amount"]) == 144.0
    # Delivery charge: 150.00
    assert float(order["delivery_charge"]) == 150.0
    # Grand Total: 1600 + 288 + 150 = 2038.00
    assert float(order["grand_total"]) == 2038.0

    # Verify notification created for supplier
    notifs = client.get("/api/notifications", headers=user_header).json()
    assert len(notifs) >= 1
    assert any("CUSTOMER_ORDER" in n["category"] for n in notifs)


def test_supplier_confirm_payment_and_shipment_reduces_inventory(client, auth):
    """Supplier confirms payment, notifies inventory to ship; stock is reduced."""
    cust, prod, wh, _ = _setup_master_data(client, auth)
    wh_user = auth("warehouse")
    purchase_user = auth("purchase")

    # 1. Add initial stock into warehouse (receipt of 10 laptops)
    client.post(
        "/api/inventory/movements",
        json={"product_id": prod["id"], "warehouse_id": wh["id"], "movement_type": "receipt", "quantity": 10},
        headers=wh_user,
    )
    p_info = client.get(f"/api/products/{prod['id']}", headers=wh_user).json()
    assert p_info["on_hand"] == 10

    # 2. Place customer order for 3 laptops
    order = client.post(
        "/api/orders",
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": 3}],
            "delivery_charge": 150.0,
            "tax_rate": 18.0,
        },
        headers=auth("sales"),
    ).json()

    # 3. Supplier verifies payment and confirms
    confirmed = client.post(
        f"/api/orders/{order['id']}/confirm-payment",
        json={"payment_status": "PAID", "notes": "UPI Transaction ID verified"},
        headers=purchase_user,
    ).json()
    assert confirmed["status"] == "PAID_CONFIRMED"
    assert confirmed["payment_status"] == "PAID"

    # 4. Supplier notifies inventory to ship from warehouse
    shipped = client.post(
        f"/api/orders/{order['id']}/ship",
        json={"warehouse_id": wh["id"]},
        headers=purchase_user,
    ).json()
    assert shipped["status"] == "SHIPPED"

    # 5. Check product inventory balance: 10 - 3 = 7
    p_after = client.get(f"/api/products/{prod['id']}", headers=wh_user).json()
    assert p_after["on_hand"] == 7


def test_shipment_blocked_if_insufficient_stock(client, auth):
    """If inventory does not have enough items to ship, shipment is safely blocked."""
    cust, prod, wh, _ = _setup_master_data(client, auth)
    wh_user = auth("warehouse")

    # Stock is 0 right now
    order = client.post(
        "/api/orders",
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": 5}],
            "delivery_charge": 0.0,
        },
        headers=auth("sales"),
    ).json()

    # Try to ship 5 items when available is 0
    res = client.post(
        f"/api/orders/{order['id']}/ship",
        json={"warehouse_id": wh["id"]},
        headers=wh_user,
    )
    assert res.status_code == 400
    assert "Insufficient stock" in res.json()["detail"]


def test_procurement_from_big_companies_and_receiving_stock(client, auth):
    """Supplier orders from Big Company, receives goods, and inventory increases."""
    _, prod, wh, supp = _setup_master_data(client, auth)
    purchase_user = auth("purchase")

    # Initial stock is 0
    p_before = client.get(f"/api/products/{prod['id']}", headers=purchase_user).json()
    assert p_before["on_hand"] == 0

    # 1. Place B2B Purchase Order to Big Company for 50 laptops @ cost price 500
    po_payload = {
        "supplier_id": supp["id"],
        "warehouse_id": wh["id"],
        "items": [{"product_id": prod["id"], "quantity": 50, "unit_cost": 500.0}],
        "notes": "Direct B2B purchase",
    }
    po_res = client.post("/api/procurement/orders", json=po_payload, headers=purchase_user)
    assert po_res.status_code == 201, po_res.text
    po = po_res.json()

    assert po["po_number"].startswith("PO-")
    assert po["status"] == "ORDERED"
    assert float(po["total_amount"]) == 25000.0

    # 2. Goods arrive from big company -> Receive into warehouse
    rcv_res = client.post(f"/api/procurement/orders/{po['id']}/receive", json={}, headers=purchase_user)
    assert rcv_res.status_code == 200
    assert rcv_res.json()["status"] == "RECEIVED"

    # 3. Verify warehouse inventory stock is now 50
    p_after = client.get(f"/api/products/{prod['id']}", headers=purchase_user).json()
    assert p_after["on_hand"] == 50


def test_ai_assistant_customer_orders_and_sales_intents(client, auth):
    """AI Assistant responds accurately to customer orders and GST questions."""
    cust, prod, _, _ = _setup_master_data(client, auth)
    sales_header = auth("sales")

    # Place an order
    client.post(
        "/api/orders",
        json={"customer_id": cust["id"], "items": [{"product_id": prod["id"], "quantity": 1}]},
        headers=sales_header,
    )

    manager = auth("manager")

    # 1. Ask about customer orders
    res_orders = client.post("/api/ai/ask", json={"question": "Show customer orders status"}, headers=manager).json()
    assert res_orders["intent"] == "customer_orders"
    assert "Customer Orders Status" in res_orders["answer"]

    # 2. Ask about sales / GST
    res_sales = client.post("/api/ai/ask", json={"question": "What is our revenue and GST collected?"}, headers=manager).json()
    assert res_sales["intent"] == "sales_summary"
    assert "GST" in res_sales["answer"]
