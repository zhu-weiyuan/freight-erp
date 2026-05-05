"""安全修复测试。"""
from app.main import app


def test_order_status_transition_enforced(client, admin_jwt):
    """订单状态流转必须经过状态机校验，不能跳过中间状态。"""
    # Create order (starts as pending)
    resp = client.post(
        "/api/v1/orders/",
        json={
            "transport_mode": "sea",
            "port_of_loading": "Shanghai",
            "port_of_discharge": "Tokyo",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    order_id = resp.json()["id"]

    # Try to jump from pending -> completed (should be blocked)
    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "completed"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 400

    # Valid transition: pending -> booking
    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "booking"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "booking"


def test_register_requires_auth(client, viewer_jwt):
    """注册接口需要管理员权限，普通用户不能创建其他用户。"""
    # Without auth token
    resp = client.post("/api/v1/auth/register", json={
        "username": "hacker", "email": "hack@evil.com",
        "password": "pass123456", "role": "super_admin",
    })
    assert resp.status_code == 401

    # With viewer token (non-admin) — should be forbidden
    resp = client.post(
        "/api/v1/auth/register",
        json={"username": "newuser", "email": "new@test.com",
              "password": "pass123456", "role": "admin"},
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 403


def test_cors_configurable():
    """CORS 应该支持配置化白名单。"""
    from app.config import settings
    assert hasattr(settings, "ALLOWED_ORIGINS")
