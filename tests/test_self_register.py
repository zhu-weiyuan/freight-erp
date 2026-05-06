"""用户自助注册测试 — 验证注册时自动创建租户。"""
import pytest

from app.models.tenant import Tenant


def test_self_register_creates_tenant(client, db_session):
    """自助注册时自动创建租户。"""
    import time
    ts = int(time.time() * 1000)
    tenant_count_before = db_session.query(Tenant).count()

    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"newuser{ts}",
        "email": f"new{ts}@example.com",
        "password": "pass123456",
        "full_name": "新用户",
        "company_name": f"新公司科技{ts}",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == f"newuser{ts}"
    assert data["is_active"] is True

    # 验证租户已创建
    tenant_count_after = db_session.query(Tenant).count()
    assert tenant_count_after == tenant_count_before + 1

    # 验证租户信息
    new_tenant = db_session.query(Tenant).filter(Tenant.slug.like(f"%新公司%{ts}%")).first()
    if not new_tenant:
        new_tenant = db_session.query(Tenant).order_by(Tenant.id.desc()).first()
    assert new_tenant is not None
    assert new_tenant.name == f"新公司科技{ts}"


def test_self_register_username_unique(client):
    """用户名重复时返回 400。"""
    import time
    ts = int(time.time() * 1000)
    client.post("/api/v1/auth/self-register", json={
        "username": f"dupuser{ts}",
        "email": f"dup{ts}a@example.com",
        "password": "pass123456",
        "company_name": f"公司A{ts}",
    })

    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"dupuser{ts}",
        "email": f"dup{ts}b@example.com",
        "password": "pass123456",
        "company_name": f"公司B{ts}",
    })

    assert resp.status_code == 400


def test_self_register_email_unique(client):
    """邮箱重复时返回 400。"""
    import time
    ts = int(time.time() * 1000)
    client.post("/api/v1/auth/self-register", json={
        "username": f"user_a{ts}",
        "email": f"same{ts}@example.com",
        "password": "pass123456",
        "company_name": f"公司A{ts}",
    })

    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"user_b{ts}",
        "email": f"same{ts}@example.com",
        "password": "pass123456",
        "company_name": f"公司B{ts}",
    })

    assert resp.status_code == 400


def test_self_register_user_belongs_to_tenant(client, db_session):
    """注册的用户关联到新创建的租户。"""
    import time
    from app.models.user import User
    ts = int(time.time() * 1000)

    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"tenantuser{ts}",
        "email": f"tenant{ts}@test.com",
        "password": "pass123456",
        "full_name": "租户用户",
        "company_name": f"测试租户公司{ts}",
    })

    assert resp.status_code == 201
    user_id = resp.json()["id"]

    user = db_session.query(User).filter(User.id == user_id).first()
    assert user is not None
    assert user.tenant_id is not None
    assert user.is_tenant_admin is True


def test_self_register_no_auth_required(client):
    """自助注册不需要认证。"""
    import time
    ts = int(time.time() * 1000)
    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"noauthuser{ts}",
        "email": f"noauth{ts}@test.com",
        "password": "pass123456",
        "company_name": f"无认证公司{ts}",
    })

    assert resp.status_code == 201
