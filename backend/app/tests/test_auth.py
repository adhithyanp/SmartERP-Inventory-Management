def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_01_login_valid_returns_token(client, db):
    from app.tests.conftest import PASSWORD, make_user

    make_user(db, "admin@test.com", "admin")
    res = client.post("/api/auth/login", data={"username": "admin@test.com", "password": PASSWORD})
    assert res.status_code == 200
    assert res.json()["access_token"]


def test_login_wrong_password_rejected(client, db):
    from app.tests.conftest import make_user

    make_user(db, "admin@test.com", "admin")
    res = client.post("/api/auth/login", data={"username": "admin@test.com", "password": "wrong-pass"})
    assert res.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/customers").status_code == 401


def test_only_admin_can_create_users(client, auth):
    payload = {"email": "new@test.com", "full_name": "New", "password": "password123", "role": "sales"}
    assert client.post("/api/users", json=payload, headers=auth("sales")).status_code == 403
    assert client.post("/api/users", json=payload, headers=auth("admin")).status_code == 201


def test_sales_can_create_customer_but_warehouse_cannot(client, auth):
    body = {"name": "Acme Trading", "email": "acme@example.com"}
    assert client.post("/api/customers", json=body, headers=auth("warehouse")).status_code == 403
    res = client.post("/api/customers", json=body, headers=auth("sales"))
    assert res.status_code == 201
    assert client.get("/api/customers?q=acme", headers=auth("sales")).json()[0]["name"] == "Acme Trading"
