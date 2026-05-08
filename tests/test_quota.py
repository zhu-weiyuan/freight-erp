"""租户配额管理测试。"""


class TestQuotaAPI:
    def test_get_quota_endpoint(self, client, admin_jwt):
        """获取当前租户配额状态。"""
        resp = client.get(
            "/api/v1/tenants/quota",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "users" in data
        assert "orders_per_month" in data
        assert "tenant_id" in data
        assert "plan" in data

    def test_get_user_quota_endpoint(self, client, admin_jwt):
        """获取用户数配额详情。"""
        resp = client.get(
            "/api/v1/tenants/quota/users",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "max_users" in data
        assert "current_users" in data
        assert "remaining" in data
        assert "exceeded" in data

    def test_get_order_quota_endpoint(self, client, admin_jwt):
        """获取月度订单数配额详情。"""
        resp = client.get(
            "/api/v1/tenants/quota/orders",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "max_orders_per_month" in data
        assert "current_month_orders" in data
        assert "remaining" in data
        assert "exceeded" in data

    def test_quota_requires_auth(self, client):
        """配额查询需要认证。"""
        for path in ["/api/v1/tenants/quota", "/api/v1/tenants/quota/users", "/api/v1/tenants/quota/orders"]:
            resp = client.get(path)
            assert resp.status_code in (401, 403), f"{path} should require auth"

    def test_enterprise_tenant_unlimited(self, client, admin_jwt):
        """Enterprise 租户配额为 None（无限制）。"""
        resp = client.get(
            "/api/v1/tenants/quota",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        # Default tenant is ENTERPRISE plan → unlimited
        if data.get("plan") == "enterprise":
            assert data["users"]["max"] is None
            assert data["orders_per_month"]["max"] is None


class TestQuotaServiceLayer:
    """服务层单元测试（通过 db_session fixture）。"""

    def test_check_user_quota_free_plan(self, db_session):
        """Free plan 默认 5 用户配额。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import check_user_quota

        t = Tenant(name="FreeTest", slug=f"free-test-quota-{id(Tenant)}", plan=TenantPlan.FREE)
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        result = check_user_quota(db_session, tenant_id=t.id)
        assert result["max_users"] == 5
        assert result["current_users"] == 0
        assert result["remaining"] == 5
        assert result["exceeded"] is False

    def test_check_user_quota_enterprise_unlimited(self, db_session):
        """Enterprise plan 无用户配额限制。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import check_user_quota

        t = Tenant(name="EntTest", slug=f"ent-test-quota-{id(Tenant)}", plan=TenantPlan.ENTERPRISE)
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        result = check_user_quota(db_session, tenant_id=t.id)
        assert result["max_users"] is None
        assert result["exceeded"] is False

    def test_custom_quota_override(self, db_session):
        """自定义配额覆盖 plan 默认值。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import check_user_quota

        t = Tenant(
            name="CustomQuota",
            slug=f"custom-quota-{id(Tenant)}",
            plan=TenantPlan.BASIC,
            max_users=3,
            max_orders_per_month=10,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        result = check_user_quota(db_session, tenant_id=t.id)
        assert result["max_users"] == 3  # Override BASIC's 20

    def test_enforce_user_quota_under_limit(self, db_session):
        """未达配额不抛异常。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import enforce_user_quota

        t = Tenant(name="EnforceTest", slug=f"enforce-{id(Tenant)}", plan=TenantPlan.FREE)
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        # Should not raise — 0 users < 5 limit
        enforce_user_quota(db_session, tenant_id=t.id)

    def test_enforce_user_quota_exceeded(self, db_session):
        """达到配额应抛出 HTTPException。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.models.user import User, UserRole
        from app.services.quota_service import enforce_user_quota
        from fastapi import HTTPException

        t = Tenant(
            name="FullTest",
            slug=f"full-quota-{id(Tenant)}",
            plan=TenantPlan.FREE,
            max_users=2,  # Very low for testing
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        # Fill up the quota
        for i in range(2):
            u = User(
                username=f"quota_user_{i}_{id(t)}",
                email=f"qu{i}@test.com",
                hashed_password="hashed",
                role=UserRole.OPERATOR,
                tenant_id=t.id,
            )
            db_session.add(u)
        db_session.commit()

        # Now enforcement should fail
        with pytest.raises(HTTPException) as exc_info:
            enforce_user_quota(db_session, tenant_id=t.id)
        assert exc_info.value.status_code == 403

    def test_check_order_quota(self, db_session):
        """月度订单配额检查。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import check_order_quota

        t = Tenant(
            name="OrderQuotaTest",
            slug=f"order-quota-{id(Tenant)}",
            plan=TenantPlan.FREE,
            max_orders_per_month=100,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        result = check_order_quota(db_session, tenant_id=t.id)
        assert result["max_orders_per_month"] == 100
        assert result["current_month_orders"] == 0
        assert result["exceeded"] is False

    def test_get_quota_status(self, db_session):
        """完整配额状态。"""
        from app.models.tenant import Tenant, TenantPlan
        from app.services.quota_service import get_quota_status

        t = Tenant(name="StatusTest", slug=f"status-{id(Tenant)}", plan=TenantPlan.BASIC)
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        result = get_quota_status(db_session, tenant_id=t.id)
        assert "users" in result
        assert "orders_per_month" in result
        assert result["plan"] == "basic"


import pytest
