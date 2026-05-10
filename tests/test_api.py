"""API 测试。"""
from app.main import app


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] in ("healthy", "degraded")


def test_root(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "FreightFlow" in resp.json()["name"]


def test_login(client, admin_jwt):
    """Login returns valid token."""
    resp = client.post("/api/v1/auth/login", json={
        "username": "testadmin",
        "password": "admin123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_invalid(client):
    """Invalid credentials return 401."""
    resp = client.post("/api/v1/auth/login", json={
        "username": "nonexistent",
        "password": "wrong",
    })
    assert resp.status_code == 401


def test_register_with_admin(client, admin_jwt):
    """Admin can register new users."""
    import uuid
    unique_name = f"testuser_{uuid.uuid4().hex[:8]}"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "username": unique_name,
            "email": f"{unique_name}@example.com",
            "password": "SecureP@ss1!",
            "role": "viewer",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    if resp.status_code != 200:
        print(f"Register failed: {resp.status_code} {resp.json()}")
    assert resp.status_code == 200
    assert resp.json()["username"] == unique_name


def test_create_customer(client, admin_jwt):
    """Create a new customer."""
    resp = client.post(
        "/api/v1/customers/",
        json={
            "name": "Test Customer Co.",
            "customer_type": "shipper",
            "country": "China",
            "city": "Shanghai",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Test Customer Co."


def test_list_customers(client, admin_jwt):
    """List customers returns proper format."""
    resp = client.get("/api/v1/customers/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "items" in data


def test_dashboard(client, admin_jwt):
    """Dashboard returns summary data."""
    resp = client.get("/api/v1/dashboard/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "summary" in data
    assert "recent_orders" in data
