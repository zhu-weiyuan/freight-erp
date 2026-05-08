"""租户配额管理测试。"""
import pytest
from datetime import datetime, timedelta

from app.models.user import User, UserRole
from app.models.order import Order, TransportMode, OrderStatus
from app.models.tenant import Tenant, TenantPlan


@pytest.fixture
def free_tenant(db):
    """Free plan tenant with default quotas (5 users, 100 orders/month)."""
    t = Tenant(
        name="Free Test Tenant",
        slug=f"free-test-{pytest.helpers.rand_str()}",
        plan=TenantPlan.FREE,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@pytest.fixture
def unlimited_tenant(db):
    """Enterprise tenant with no quotas."""
    t = Tenant(
        name="Unlimited Test Tenant",
        slug=f"unlimited-test-{pytest.helpers.rand_str()}",
        plan=TenantPlan.ENTERPRISE,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@pytest.fixture
def custom_quota_tenant(db):
    """Tenant with explicit custom quotas."""
    t = Tenant(
        name="Custom Quota Tenant",
        slug=f"custom-quota-{pytest.helpers.rand_str()}",
        plan=TenantPlan.BASIC,
        max_users=3,
        max_orders_per_month=10,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@pytest.fixture
def users_in_tenant(db, free_tenant):
    """Create 4 users in the free tenant (close to limit of 5)."""
    users = []
    for i in range(4):
        u = User(
            username=f"free_user_{i}",
            email=f"free_{i}@test.com",
            hashed_password="hashed",
            role=UserRole.OPERATOR,
            tenant_id=free_tenant.id,
        )
        db.add(u)
        users.append(u)
    db.commit()
    return users


# ─── Service layer tests ──────────────────────────────────────

class TestUserQuotaService:
    def test_check_user_quota_under_limit(self, db, free_tenant, users_in_tenant):
        from app.services.quota_service import check_user_quota
        result = check_user_quota(db, tenant_id=free_tenant.id)
        assert result["tenant_id"] == free_tenant.id
        assert result["plan"] == "free"
        assert result["max_users"] == 5
        assert result["current_users"] == 4
        assert result["remaining"] == 1
        assert result["exceeded"] is False

    def test_check_user_quota_at_limit(self, db, free_tenant, users_in_tenant):
        """Add one more user to hit the limit exactly."""
        u = User(
            username="free_user_5",
            email="free_5@test.com",
            hashed_password="hashed",
            role=UserRole.OPERATOR,
            tenant_id=free_tenant.id,
        )
        db.add(u)
        db.commit()

        from app.services.quota_service import check_user_quota
        result = check_user_quota(db, tenant_id=free_tenant.id)
        assert result["current_users"] == 5
        assert result["remaining"] == 0
        assert result["exceeded"] is True

    def test_check_user_quota_unlimited(self, db, unlimited_tenant):
        from app.services.quota_service import check_user_quota
        result = check_user_quota(db, tenant_id=unlimited_tenant.id)
        assert result["max_users"] is None
        assert result["remaining"] is None
        assert result["exceeded"] is False

    def test_check_user_quota_custom_override(self, db, custom_quota_tenant):
        """Custom max_users overrides plan default."""
        from app.services.quota_service import check_user_quota
        result = check_user_quota(db, tenant_id=custom_quota_tenant.id)
        assert result["max_users"] == 3  # Custom override, not BASIC's 20

    def test_enforce_user_quota_ok(self, db, free_tenant, users_in_tenant):
        """Under limit → no exception."""
        from app.services.quota_service import enforce_user_quota
        enforce_user_quota(db, tenant_id=free_tenant.id)  # Should not raise

    def test_enforce_user_quota_exceeded(self, db, free_tenant, users_in_tenant):
        """At limit → raises HTTPException."""
        u = User(
            username="free_user_5",
            email="free_5@test.com",
            hashed_password="hashed",
            role=UserRole.OPERATOR,
            tenant_id=free_tenant.id,
        )
        db.add(u)
        db.commit()

        from app.services.quota_service import enforce_user_quota
        with pytest.raises(Exception) as exc_info:
            enforce_user_quota(db, tenant_id=free_tenant.id)
        assert "403" in str(exc_info.value) or "配额已满" in str(exc_info.value)

    def test_enforce_user_quota_unlimited(self, db, unlimited_tenant):
        from app.services.quota_service import enforce_user_quota
        enforce_user_quota(db, tenant_id=unlimited_tenant.id)  # Should not raise


class TestOrderQuotaService:
    def _create_orders(self, db, tenant_id, count, month_offset=0):
        """Helper to create N orders in a specific month."""
        target_month = datetime.utcnow().replace(day=1) - timedelta(days=30 * month_offset)
        for i in range(count):
            o = Order(
                order_no=f"QTEST-{tenant_id}-{i}",
                transport_mode=TransportMode.SEA,
                status=OrderStatus.PENDING,
                tenant_id=tenant_id,
                created_at=target_month + timedelta(hours=i),
            )
            db.add(o)
        db.commit()

    def test_check_order_quota_under_limit(self, db, custom_quota_tenant):
        """Custom tenant: max 10 orders/month. Create 5."""
        self._create_orders(db, custom_quota_tenant.id, 5)
        from app.services.quota_service import check_order_quota
        result = check_order_quota(db, tenant_id=custom_quota_tenant.id)
        assert result["max_orders_per_month"] == 10
        assert result["current_month_orders"] == 5
        assert result["remaining"] == 5
        assert result["exceeded"] is False

    def test_check_order_quota_at_limit(self, db, custom_quota_tenant):
        """Create exactly 10 orders to hit the limit."""
        self._create_orders(db, custom_quota_tenant.id, 10)
        from app.services.quota_service import check_order_quota
        result = check_order_quota(db, tenant_id=custom_quota_tenant.id)
        assert result["current_month_orders"] == 10
        assert result["remaining"] == 0
        assert result["exceeded"] is True

    def test_check_order_quota_unlimited(self, db, unlimited_tenant):
        self._create_orders(db, unlimited_tenant.id, 50)
        from app.services.quota_service import check_order_quota
        result = check_order_quota(db, tenant_id=unlimited_tenant.id)
        assert result["max_orders_per_month"] is None
        assert result["exceeded"] is False

    def test_check_order_quota_previous_month_not_counted(self, db, custom_quota_tenant):
        """Orders from previous month should not count."""
        self._create_orders(db, custom_quota_tenant.id, 10, month_offset=1)
        from app.services.quota_service import check_order_quota
        result = check_order_quota(db, tenant_id=custom_quota_tenant.id)
        assert result["current_month_orders"] == 0

    def test_enforce_order_quota_ok(self, db, custom_quota_tenant):
        self._create_orders(db, custom_quota_tenant.id, 5)
        from app.services.quota_service import enforce_order_quota
        enforce_order_quota(db, tenant_id=custom_quota_tenant.id)  # Should not raise

    def test_enforce_order_quota_exceeded(self, db, custom_quota_tenant):
        self._create_orders(db, custom_quota_tenant.id, 10)
        from app.services.quota_service import enforce_order_quota
        with pytest.raises(Exception) as exc_info:
            enforce_order_quota(db, tenant_id=custom_quota_tenant.id)
        assert "403" in str(exc_info.value) or "配额已满" in str(exc_info.value)


class TestGetQuotaStatus:
    def test_full_quota_status(self, db, custom_quota_tenant):
        from app.services.quota_service import get_quota_status
        result = get_quota_status(db, tenant_id=custom_quota_tenant.id)
        assert "tenant_id" in result
        assert "plan" in result
        assert "users" in result
        assert "orders_per_month" in result
        assert result["users"]["max"] == 3
        assert result["orders_per_month"]["max"] == 10

    def test_quota_status_no_tenant(self, db):
        from app.services.quota_service import get_quota_status
        result = get_quota_status(db, tenant_id=None)
        assert result["tenant_id"] is None


# ─── API endpoint tests ──────────────────────────────────────

class TestQuotaAPI:
    def test_get_quota_endpoint(self, client, auth_headers, tenant):
        resp = client.get("/api/v1/tenants/quota", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "users" in data
        assert "orders_per_month" in data

    def test_get_user_quota_endpoint(self, client, auth_headers, tenant):
        resp = client.get("/api/v1/tenants/quota/users", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "max_users" in data
        assert "current_users" in data

    def test_get_order_quota_endpoint(self, client, auth_headers, tenant):
        resp = client.get("/api/v1/tenants/quota/orders", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "max_orders_per_month" in data
        assert "current_month_orders" in data

    def test_quota_requires_auth(self, client):
        resp = client.get("/api/v1/tenants/quota")
        assert resp.status_code in (401, 403)
