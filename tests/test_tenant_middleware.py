"""多租户上下文和中间件测试。"""
import pytest

from app.core.tenant import (
    get_current_tenant_id,
    is_super_admin,
    set_current_tenant,
    clear_current_tenant,
    inject_tenant_on_create,
)


class TestTenantContext:
    def test_default_is_none(self):
        """默认租户 ID 为 None。"""
        assert get_current_tenant_id() is None

    def test_default_not_super_admin(self):
        """默认不是超管。"""
        assert is_super_admin() is False

    def test_set_and_get(self):
        """设置和获取租户 ID。"""
        set_current_tenant(42, is_super_admin=False)
        try:
            assert get_current_tenant_id() == 42
            assert is_super_admin() is False
        finally:
            clear_current_tenant()

    def test_super_admin_flag(self):
        """超管标志正确设置。"""
        set_current_tenant(1, is_super_admin=True)
        try:
            assert get_current_tenant_id() == 1
            assert is_super_admin() is True
        finally:
            clear_current_tenant()

    def test_clear_resets_to_defaults(self):
        """清理后恢复默认值。"""
        set_current_tenant(99, is_super_admin=True)
        clear_current_tenant()
        assert get_current_tenant_id() is None
        assert is_super_admin() is False


class TestInjectTenantOnCreate:
    def test_injects_tenant_id(self):
        """自动注入 tenant_id。"""
        set_current_tenant(7, is_super_admin=False)
        try:
            obj = type("MockModel", (), {"tenant_id": None})()
            inject_tenant_on_create(obj)
            assert obj.tenant_id == 7
        finally:
            clear_current_tenant()

    def test_does_not_override_existing(self):
        """不覆盖已设置的 tenant_id。"""
        set_current_tenant(7, is_super_admin=False)
        try:
            obj = type("MockModel", (), {"tenant_id": 99})()
            inject_tenant_on_create(obj)
            assert obj.tenant_id == 99  # Should not be overridden
        finally:
            clear_current_tenant()

    def test_handles_missing_attribute(self):
        """对象没有 tenant_id 属性时不报错。"""
        set_current_tenant(7, is_super_admin=False)
        try:
            obj = type("MockModel", (), {})()
            inject_tenant_on_create(obj)  # Should not raise
        finally:
            clear_current_tenant()


class TestTenantMiddlewareIntegration:
    def test_public_paths_skip_tenant(self, client):
        """公开路径不需要租户上下文。"""
        resp = client.get("/api/health")
        assert resp.status_code == 200

    def test_protected_path_requires_auth(self, client):
        """受保护路径需要认证（JWT 中包含 tenant_id）。"""
        resp = client.get("/api/v1/customers/")
        assert resp.status_code in (401, 403)

    def test_valid_token_sets_tenant_context(self, client, admin_jwt):
        """有效 JWT 能正常访问受保护路径。"""
        resp = client.get(
            "/api/v1/customers/",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
