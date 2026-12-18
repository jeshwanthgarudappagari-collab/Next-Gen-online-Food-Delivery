import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client


def _login(client, email: str, password: str = "Demo@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["token"]


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["storage_backend"] == "local"


def test_role_based_order_lifecycle(client):
    customer_token = _login(client, "customer@example.com")
    restaurant_token = _login(client, "restaurant@example.com")
    rider_token = _login(client, "rider@example.com")

    # 1. Customer lists restaurants and places an order
    rest_res = client.get("/api/restaurants")
    assert rest_res.status_code == 200
    restaurants = rest_res.get_json()["restaurants"]
    assert len(restaurants) >= 1

    order_res = client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={
            "restaurant_id": "rest-1",
            "delivery_address": "100 Indiranagar 100ft Rd",
            "items": [{"item_id": "item-101", "quantity": 2}],
        },
    )
    assert order_res.status_code == 201
    order = order_res.get_json()["order"]
    order_id = order["order_id"]
    assert order["status"] == "PLACED"
    assert order["total_amount"] == 498.0

    # 2. Customer cannot accept their own order (RBAC check)
    forbidden_res = client.patch(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"status": "CONFIRMED"},
    )
    assert forbidden_res.status_code == 403

    # 3. Restaurant advances order: CONFIRMED -> PREPARING -> READY_FOR_PICKUP
    for next_status in ("CONFIRMED", "PREPARING", "READY_FOR_PICKUP"):
        res = client.patch(
            f"/api/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {restaurant_token}"},
            json={"status": next_status},
        )
        assert res.status_code == 200
        assert res.get_json()["order"]["status"] == next_status

    # 4. Delivery partner claims and delivers order
    avail_res = client.get(
        "/api/delivery/available",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert avail_res.status_code == 200
    assert any(o["order_id"] == order_id for o in avail_res.get_json()["orders"])

    claim_res = client.post(
        f"/api/delivery/{order_id}/claim",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert claim_res.status_code == 200
    assert claim_res.get_json()["order"]["delivery_partner_name"] == "Rohan Verma"

    for next_status in ("PICKED_UP", "OUT_FOR_DELIVERY", "DELIVERED"):
        res = client.patch(
            f"/api/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {rider_token}"},
            json={"status": next_status},
        )
        assert res.status_code == 200
        assert res.get_json()["order"]["status"] == next_status


def test_restaurant_menu_crud(client):
    restaurant_token = _login(client, "restaurant@example.com")
    headers = {"Authorization": f"Bearer {restaurant_token}"}

    add_res = client.post(
        "/api/restaurants/rest-1/menu",
        headers=headers,
        json={"name": "Mango Lassi", "price": 110, "category": "Beverages"},
    )
    assert add_res.status_code == 201
    item_id = add_res.get_json()["item"]["item_id"]

    patch_res = client.patch(
        f"/api/restaurants/rest-1/menu/{item_id}",
        headers=headers,
        json={"is_available": False, "price": 125},
    )
    assert patch_res.status_code == 200
    assert patch_res.get_json()["item"]["price"] == 125.0
    assert patch_res.get_json()["item"]["is_available"] is False

    del_res = client.delete(
        f"/api/restaurants/rest-1/menu/{item_id}",
        headers=headers,
    )
    assert del_res.status_code == 200
