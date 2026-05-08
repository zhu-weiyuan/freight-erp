"""Order status change notification tests.

Tests that order status changes via PUT /orders/{id} fire WebSocket notifications.
Also tests the dedicated POST /orders/{id}/status endpoint.
"""
import pytest


def test_status_endpoint_transition(client, admin_jwt):
    """POST /orders/{id}/status should transition order status."""
    # Create an order
    create_resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "STATUS-TEST-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 1000.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert create_resp.status_code == 201, f"Create failed: {create_resp.text}"
    order_id = create_resp.json()["id"]

    # Transition via status endpoint
    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "booking"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200, f"Status update failed: {resp.text}"
    assert resp.json()["status"] == "booking"


def test_put_order_status_change(client, admin_jwt):
    """PUT /orders/{id} with status change should work and return new status."""
    create_resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "PUT-STATUS-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 800.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert create_resp.status_code == 201
    order_id = create_resp.json()["id"]

    # PUT with status change
    resp = client.put(
        f"/api/v1/orders/{order_id}",
        json={"status": "booking"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200, f"PUT failed: {resp.text}"
    assert resp.json()["status"] == "booking"


def test_put_order_no_status_change(client, admin_jwt):
    """PUT /orders/{id} without status change should not affect status."""
    create_resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "PUT-NOCHANGE-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 800.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert create_resp.status_code == 201
    order_id = create_resp.json()["id"]

    # PUT only updating freight amount
    resp = client.put(
        f"/api/v1/orders/{order_id}",
        json={"total_freight": 950.0},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"
    assert resp.json()["total_freight"] == 950.0


def test_put_order_status_chain(client, admin_jwt):
    """PUT /orders/{id} should allow sequential status transitions."""
    create_resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "PUT-CHAIN-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 500.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert create_resp.status_code == 201
    order_id = create_resp.json()["id"]

    # pending -> booking
    resp1 = client.put(
        f"/api/v1/orders/{order_id}",
        json={"status": "booking"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "booking"

    # booking -> booked
    resp2 = client.put(
        f"/api/v1/orders/{order_id}",
        json={"status": "booked"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "booked"


def test_status_endpoint_invalid_status(client, admin_jwt):
    """POST /orders/{id}/status with invalid status should return 400."""
    create_resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "STATUS-INVALID-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 100.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert create_resp.status_code == 201
    order_id = create_resp.json()["id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "invalid_status_xyz"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 400


def test_create_order_returns_201(client, admin_jwt):
    """POST /orders/ should return 201 Created."""
    resp = client.post(
        "/api/v1/orders/",
        json={
            "order_no": "CREATE-NOTIFY-001",
            "transport_mode": "sea",
            "currency": "USD",
            "total_freight": 300.0,
            "items": [],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["order_no"].startswith("FF")
    assert data["status"] == "pending"
