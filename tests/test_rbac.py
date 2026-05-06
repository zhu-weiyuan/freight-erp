"""RBAC 权限矩阵测试 — 验证各角色的权限边界。"""
import pytest

from app.models.user import UserRole
from app.core.permissions import has_permission, get_permissions


# ─── 单元测试：权限矩阵逻辑 ──────────────────────

class TestPermissionMatrix:
    """纯逻辑测试，不依赖数据库。"""

    def _make_user(self, role: UserRole):
        return type("MockUser", (), {"role": role})()

    # super_admin: 所有权限
    def test_super_admin_all_permissions(self):
        user = self._make_user(UserRole.SUPER_ADMIN)
        for perm in ["users:*", "customers:*", "orders:*", "shipments:*",
                      "invoices:*", "schedules:*", "documents:*", "reports:*",
                      "system:*", "audit:*"]:
            assert has_permission(user, perm), f"super_admin should have {perm}"

    def test_super_admin_wildcard_expansion(self):
        user = self._make_user(UserRole.SUPER_ADMIN)
        # Wildcard 'orders:*' should match 'orders:read', 'orders:create', etc.
        assert has_permission(user, "orders:read")
        assert has_permission(user, "orders:create")
        assert has_permission(user, "orders:update")
        assert has_permission(user, "orders:delete")

    # admin: 大部分权限，无 system:*
    def test_admin_no_system(self):
        user = self._make_user(UserRole.ADMIN)
        assert not has_permission(user, "system:*")
        assert not has_permission(user, "system:config")

    def test_admin_has_audit_view(self):
        user = self._make_user(UserRole.ADMIN)
        assert has_permission(user, "audit:view")

    def test_admin_no_audit_manage(self):
        user = self._make_user(UserRole.ADMIN)
        assert not has_permission(user, "audit:update")

    # sales: 有限权限
    def test_sales_can_create_orders(self):
        user = self._make_user(UserRole.SALES)
        assert has_permission(user, "orders:create")
        assert has_permission(user, "orders:read")
        assert has_permission(user, "orders:update")

    def test_sales_cannot_delete_orders(self):
        user = self._make_user(UserRole.SALES)
        assert not has_permission(user, "orders:delete")

    def test_sales_can_create_customers(self):
        user = self._make_user(UserRole.SALES)
        assert has_permission(user, "customers:create")

    def test_sales_cannot_manage_invoices(self):
        user = self._make_user(UserRole.SALES)
        assert has_permission(user, "invoices:read")
        assert not has_permission(user, "invoices:create")
        assert not has_permission(user, "invoices:update")

    # operator: 运营权限
    def test_operator_full_orders(self):
        user = self._make_user(UserRole.OPERATOR)
        assert has_permission(user, "orders:*")

    def test_operator_full_shipments(self):
        user = self._make_user(UserRole.OPERATOR)
        assert has_permission(user, "shipments:*")

    def test_operator_cannot_manage_users(self):
        user = self._make_user(UserRole.OPERATOR)
        assert not has_permission(user, "users:create")
        assert not has_permission(user, "users:update")

    # finance: 财务权限
    def test_finance_full_invoices(self):
        user = self._make_user(UserRole.FINANCE)
        assert has_permission(user, "invoices:*")

    def test_finance_read_only_orders(self):
        user = self._make_user(UserRole.FINANCE)
        assert has_permission(user, "orders:read")
        assert not has_permission(user, "orders:create")
        assert not has_permission(user, "orders:update")

    def test_finance_full_reports(self):
        user = self._make_user(UserRole.FINANCE)
        assert has_permission(user, "reports:*")

    # viewer: 只读
    def test_viewer_read_only(self):
        user = self._make_user(UserRole.VIEWER)
        assert has_permission(user, "customers:read")
        assert has_permission(user, "orders:read")
        assert has_permission(user, "shipments:read")
        assert has_permission(user, "invoices:read")

    def test_viewer_no_write(self):
        user = self._make_user(UserRole.VIEWER)
        assert not has_permission(user, "customers:create")
        assert not has_permission(user, "customers:update")
        assert not has_permission(user, "customers:delete")
        assert not has_permission(user, "orders:create")
        assert not has_permission(user, "invoices:create")

    def test_viewer_no_audit(self):
        user = self._make_user(UserRole.VIEWER)
        assert not has_permission(user, "audit:view")

    # Edge cases
    def test_unknown_permission_returns_false(self):
        user = self._make_user(UserRole.SUPER_ADMIN)
        assert not has_permission(user, "nonexistent:action")

    def test_empty_permission_returns_false(self):
        user = self._make_user(UserRole.ADMIN)
        assert not has_permission(user, "")


# ─── 集成测试：API 端点权限控制 ──────────────

def test_viewer_can_list_customers(client, viewer_jwt):
    """Viewer 可以只读查询客户列表。"""
    resp = client.get(
        "/api/v1/customers/",
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 200


def test_viewer_cannot_create_customer(client, viewer_jwt):
    """Viewer 不能创建客户。"""
    resp = client.post(
        "/api/v1/customers/",
        json={"name": "测试客户", "country": "CN"},
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 403


def test_viewer_can_list_orders(client, viewer_jwt):
    """Viewer 可以只读查询订单列表。"""
    resp = client.get(
        "/api/v1/orders/",
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 200


def test_viewer_cannot_create_order(client, viewer_jwt):
    """Viewer 不能创建订单。"""
    resp = client.post(
        "/api/v1/orders/",
        json={"customer_id": 1, "currency": "USD", "items": []},
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 403


def test_unauthenticated_access_denied(client):
    """未认证请求返回 401。"""
    for path in ["/api/v1/customers/", "/api/v1/orders/", "/api/v1/dashboard/"]:
        resp = client.get(path)
        assert resp.status_code in (401, 403), f"{path} should deny unauthenticated"


def test_public_endpoints_no_auth(client):
    """公开端点不需要认证。"""
    # Login
    resp = client.post("/api/v1/auth/login", json={
        "username": "testadmin", "password": "admin123"
    })
    # May return 401 if user doesn't exist, but should not be a routing error
    assert resp.status_code in (200, 401)

    # Self-register
    import time
    ts = int(time.time() * 1000)
    resp = client.post("/api/v1/auth/self-register", json={
        "username": f"rbactest{ts}",
        "email": f"rbac{ts}@test.com",
        "password": "pass123456",
        "company_name": f"RBAC测试{ts}",
    })
    assert resp.status_code == 201
