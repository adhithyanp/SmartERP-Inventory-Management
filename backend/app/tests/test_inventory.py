def _setup(client, auth, min_stock=0, target_stock=0):
    admin = auth("admin")
    product = client.post(
        "/api/products",
        json={"sku": "LAP-001", "name": "Laptop", "min_stock": min_stock, "target_stock": target_stock},
        headers=admin,
    ).json()
    wh = client.post("/api/inventory/warehouses", json={"name": "Main"}, headers=admin).json()
    return product["id"], wh["id"]


def _move(client, headers, pid, wid, kind, qty):
    return client.post(
        "/api/inventory/movements",
        json={"product_id": pid, "warehouse_id": wid, "movement_type": kind, "quantity": qty},
        headers=headers,
    )


def _on_hand(client, headers, pid):
    return client.get(f"/api/products/{pid}", headers=headers).json()["on_hand"]


def test_inv_01_receipt_increases_stock(client, auth):
    pid, wid = _setup(client, auth)
    assert _move(client, auth("warehouse"), pid, wid, "receipt", 10).status_code == 201
    assert _on_hand(client, auth("warehouse"), pid) == 10


def test_inv_02_delivery_decreases_stock(client, auth):
    pid, wid = _setup(client, auth)
    h = auth("warehouse")
    _move(client, h, pid, wid, "receipt", 10)
    assert _move(client, h, pid, wid, "delivery", 3).status_code == 201
    assert _on_hand(client, h, pid) == 7


def test_inv_03_delivery_more_than_available_is_blocked(client, auth):
    pid, wid = _setup(client, auth)
    h = auth("warehouse")
    _move(client, h, pid, wid, "receipt", 5)
    res = _move(client, h, pid, wid, "delivery", 6)
    assert res.status_code == 400
    assert "Insufficient stock" in res.json()["detail"]
    assert _on_hand(client, h, pid) == 5  # unchanged


def test_negative_adjustment_cannot_go_below_zero(client, auth):
    pid, wid = _setup(client, auth)
    h = auth("warehouse")
    _move(client, h, pid, wid, "receipt", 4)
    assert _move(client, h, pid, wid, "adjustment", -5).status_code == 400
    assert _move(client, h, pid, wid, "adjustment", -1).status_code == 201
    assert _on_hand(client, h, pid) == 3


def test_invalid_quantities_rejected(client, auth):
    pid, wid = _setup(client, auth)
    h = auth("warehouse")
    assert _move(client, h, pid, wid, "receipt", 0).status_code == 400
    assert _move(client, h, pid, wid, "receipt", -2).status_code == 400
    assert _move(client, h, pid, wid, "adjustment", 0).status_code == 400


def test_sales_user_cannot_post_stock_movements(client, auth):
    pid, wid = _setup(client, auth)
    assert _move(client, auth("sales"), pid, wid, "receipt", 5).status_code == 403


def test_auto_01_low_stock_suggests_replenishment(client, auth):
    # Guide example: target 30, projected stock 3 -> suggest 27
    pid, wid = _setup(client, auth, min_stock=10, target_stock=30)
    h = auth("warehouse")
    _move(client, h, pid, wid, "receipt", 3)
    items = client.get("/api/inventory/low-stock", headers=h).json()
    assert len(items) == 1
    assert items[0]["on_hand"] == 3
    assert items[0]["suggested_quantity"] == 27


def test_duplicate_sku_rejected(client, auth):
    _setup(client, auth)
    res = client.post("/api/products", json={"sku": "LAP-001", "name": "Dup"}, headers=auth("admin"))
    assert res.status_code == 409


def test_dashboard_overview_matches_records(client, auth):
    pid, wid = _setup(client, auth)
    h = auth("warehouse")
    _move(client, h, pid, wid, "receipt", 10)
    _move(client, h, pid, wid, "delivery", 4)
    data = client.get("/api/analytics/overview", headers=h).json()
    assert data["total_units_in_stock"] == 6
    assert data["products"] == 1
    assert data["stock_movements"] == 2
