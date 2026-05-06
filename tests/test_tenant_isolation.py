"""多租户数据隔离测试。

验证 tenant_aware_query 正确过滤不同租户的数据。
"""
import pytest
from sqlalchemy.orm import Session

from app.models.tenant import Tenant, TenantStatus, TenantPlan
from app.models.user import User, UserRole
from app.models.customer import Customer
from app.core.security import create_access_token, get_password_hash
from app.core.tenant import (
    set_current_tenant, clear_current_tenant, get_current_tenant_id,
    tenant_aware_query, inject_tenant_on_create, is_super_admin,
)


# ─── 测试：tenant_aware_query 核心逻辑 ──────────────────────

def test_tenant_query_filters_by_tenant(db_session: Session):
    """tenant_aware_query 根据当前租户过滤数据。"""
    # 创建两个租户
    tenant_a = Tenant(name="A", slug="a", status=TenantStatus.ACTIVE, plan=TenantPlan.PRO)
    tenant_b = Tenant(name="B", slug="b", status=TenantStatus.ACTIVE, plan=TenantPlan.BASIC)
    db_session.add_all([tenant_a, tenant_b])
    db_session.flush()

    # 创建两个客户，分别属于不同租户
    cust_a = Customer(name="客户A", tenant_id=tenant_a.id)
    cust_b = Customer(name="客户B", tenant_id=tenant_b.id)
    db_session.add_all([cust_a, cust_b])
    db_session.commit()

    # 设置当前租户为 A
    set_current_tenant(tenant_a.id, is_super_admin=False)
    try:
        q = tenant_aware_query(db_session, Customer)
        results = q.all()
        names = [c.name for c in results]
        assert "客户A" in names
        assert "客户B" not in names
    finally:
        clear_current_tenant()

    # 设置当前租户为 B
    set_current_tenant(tenant_b.id, is_super_admin=False)
    try:
        q = tenant_aware_query(db_session, Customer)
        results = q.all()
        names = [c.name for c in results]
        assert "客户B" in names
        assert "客户A" not in names
    finally:
        clear_current_tenant()


def test_super_admin_sees_all_tenants(db_session: Session):
    """super_admin 可以查看所有租户数据。"""
    tenant_a = Tenant(name="A", slug="sa-a", status=TenantStatus.ACTIVE, plan=TenantPlan.PRO)
    cust_a = Customer(name="SA客户A", tenant_id=tenant_a.id)
    db_session.add_all([tenant_a, cust_a])
    db_session.flush()

    tenant_b = Tenant(name="B", slug="sa-b", status=TenantStatus.ACTIVE, plan=TenantPlan.FREE)
    cust_b = Customer(name="SA客户B", tenant_id=tenant_b.id)
    db_session.add_all([tenant_b, cust_b])
    db_session.commit()

    # super_admin 设置租户为 A，但仍能看到所有数据
    set_current_tenant(tenant_a.id, is_super_admin=True)
    try:
        q = tenant_aware_query(db_session, Customer)
        results = q.all()
        names = [c.name for c in results]
        assert "SA客户A" in names
        assert "SA客户B" in names  # super_admin 能看到所有租户
    finally:
        clear_current_tenant()


def test_inject_tenant_on_create(db_session: Session):
    """inject_tenant_on_create 自动注入 tenant_id。"""
    set_current_tenant(99, is_super_admin=False)
    try:
        customer = Customer(name="自动注入")
        assert customer.tenant_id is None
        inject_tenant_on_create(customer)
        assert customer.tenant_id == 99

        db_session.add(customer)
        db_session.commit()

        saved = db_session.query(Customer).filter(Customer.id == customer.id).first()
        assert saved.tenant_id == 99
    finally:
        clear_current_tenant()


def test_tenant_user_assignment(db_session: Session):
    """用户关联到租户。"""
    import time
    ts = int(time.time() * 1000)
    tenant = Tenant(name=f"测试租户{ts}", slug=f"test-user-{ts}", status=TenantStatus.ACTIVE, plan=TenantPlan.PRO)
    db_session.add(tenant)
    db_session.flush()

    user = User(
        username=f"tenant_test_{ts}",
        email=f"tenant{ts}@test.com",
        hashed_password=get_password_hash("pass"),
        role=UserRole.ADMIN,
        tenant_id=tenant.id,
    )
    db_session.add(user)
    db_session.commit()

    assert user.tenant_id == tenant.id


def test_tenant_crud_api_exists(client, admin_jwt):
    """租户管理 API 存在且 super_admin 可访问。"""
    resp = client.get("/api/v1/tenants/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


def test_tenant_token_contains_tenant_id():
    """JWT token 包含 tenant_id。"""
    token = create_access_token({
        "sub": "1",
        "role": "admin",
        "tenant_id": 42,
        "is_tenant_admin": True,
    })
    from app.core.security import decode_access_token
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["tenant_id"] == 42
