"""订单高级搜索 + 报表导出权限控制 测试。"""
import pytest

from datetime import datetime

from app.models.order import Order, TransportMode, TradeTerm, OrderStatus
from app.core.tenant import inject_tenant_on_create


# ─── Helper ──────────────────────────────────────────────

def _auth_headers(jwt):
    return {"Authorization": "Bearer " + jwt}


SEARCH_ORDERS_PREFIX = "/api/v1/search/orders"
EXPORT_PREFIX = "/api/v1/reports/export"


# ─── Fixtures for sample orders ──────────────────────────

@pytest.fixture(scope="session")
def _sample_orders(_shared_client, _admin_token):
    """Session-scoped: 创建用于搜索测试的样本订单（避免与函数级 session 冲突）。"""
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        # Clean up any existing test orders first
        for o in db.query(Order).filter(Order.order_no.like("ADV-TEST-%")).all():
            db.delete(o)
        db.commit()
        
        orders = []
        from app.models.user import User
        admin = db.query(User).filter(User.username == "testadmin").first()
        for i, (mode, term, pol, pod, status) in enumerate([
            ("sea", "FOB", "Shanghai", "Los Angeles", OrderStatus.BOOKING),
            ("air", "CIF", "Beijing", "New York", OrderStatus.IN_TRANSIT),
            ("sea", "DDP", "Shenzhen", "Hamburg", OrderStatus.COMPLETED),
            ("rail", "EXW", "Yiwu", "Madrid", OrderStatus.BOOKED),
            ("truck", "FCA", "Guangzhou", "Hanoi", OrderStatus.PENDING),
        ]):
            order = Order(
                order_no=f"ADV-TEST-{i+1:04d}",
                transport_mode=mode,
                trade_term=term,
                port_of_loading=pol,
                port_of_discharge=pod,
                status=status,
                sales_person_id=admin.id if i < 3 else None,
                container_type="20GP",
                container_count=1 + i,
                total_weight=1000 * (i + 1),
                created_at=datetime.now(),  # local time, matches date.today()
            )
            inject_tenant_on_create(order)
            db.add(order)
            orders.append(order)
        db.commit()
        for o in orders:
            db.refresh(o)
    finally:
        db.close()
    return orders


@pytest.fixture
def sample_orders(_sample_orders):
    """Function-scoped wrapper for session-scoped sample orders."""
    return _sample_orders


@pytest.fixture(scope="session")
def admin_user_id(_sample_orders):
    """Get the admin user ID used in sample orders."""
    from app.database import SessionLocal
    from app.models.user import User
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "testadmin").first()
    db.close()
    return admin.id


# ─── Fixtures for role-specific JWTs ─────────────────────

@pytest.fixture(scope="session")
def _sales_token(_shared_client):
    """Create sales user and get JWT token once per session."""
    from app.database import SessionLocal
    from app.models.user import User, UserRole
    from app.models.tenant import Tenant
    from app.core.security import get_password_hash

    db = SessionLocal()
    tenant = db.query(Tenant).filter(Tenant.slug == "default").first()
    existing = db.query(User).filter(User.username == "sales_user").first()
    if not existing:
        sales = User(
            username="sales_user",
            email="sales@test.com",
            hashed_password=get_password_hash("Passw0rd!"),
            role=UserRole.SALES,
            is_active=True,
            tenant_id=tenant.id if tenant else None,
        )
        db.add(sales)
        db.commit()
    db.close()

    resp = _shared_client.post("/api/v1/auth/login", json={
        "username": "sales_user",
        "password": "Passw0rd!",
    })
    if resp.status_code != 200:
        raise RuntimeError(f"Sales login failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]


@pytest.fixture
def sales_jwt(_sales_token):
    return _sales_token


@pytest.fixture(scope="session")
def _operator_token(_shared_client):
    """Create operator user and get JWT token once per session."""
    from app.database import SessionLocal
    from app.models.user import User, UserRole
    from app.models.tenant import Tenant
    from app.core.security import get_password_hash

    db = SessionLocal()
    tenant = db.query(Tenant).filter(Tenant.slug == "default").first()
    existing = db.query(User).filter(User.username == "operator_user").first()
    if not existing:
        operator = User(
            username="operator_user",
            email="operator@test.com",
            hashed_password=get_password_hash("Passw0rd!"),
            role=UserRole.OPERATOR,
            is_active=True,
            tenant_id=tenant.id if tenant else None,
        )
        db.add(operator)
        db.commit()
    db.close()

    resp = _shared_client.post("/api/v1/auth/login", json={
        "username": "operator_user",
        "password": "Passw0rd!",
    })
    if resp.status_code != 200:
        raise RuntimeError(f"Operator login failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]


@pytest.fixture
def operator_jwt(_operator_token):
    return _operator_token


# ─── 高级搜索测试 ────────────────────────────────────────

def test_search_orders_by_keyword(client, admin_jwt, sample_orders):
    """关键词搜索匹配订单号。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=ADV-TEST-0001",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert any("ADV-TEST-0001" in item["order_no"] for item in data["items"])


def test_search_orders_by_keyword_partial(client, admin_jwt, sample_orders):
    """关键词部分匹配（模糊搜索）。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=ADV-TEST",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 5
    assert all("ADV-TEST" in item["order_no"] for item in data["items"])


def test_search_orders_by_status(client, admin_jwt, sample_orders):
    """按状态过滤。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&status=booking",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["status"] == "booking" for item in data["items"])


def test_search_orders_by_transport_mode(client, admin_jwt, sample_orders):
    """按运输方式过滤。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&transport_mode=air",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["transport_mode"] == "air" for item in data["items"])


def test_search_orders_by_trade_term(client, admin_jwt, sample_orders):
    """按贸易条款过滤。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&trade_term=DDP",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["trade_term"] == "DDP" for item in data["items"])


def test_search_orders_by_port(client, admin_jwt, sample_orders):
    """按港口过滤（模糊匹配）。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&port_of_loading=Shanghai",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all("Shanghai" in item["port_of_loading"] for item in data["items"])

    # 卸货港过滤
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&port_of_discharge=Los%20Angeles",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all("Los Angeles" in item["port_of_discharge"] for item in data["items"])


def test_search_orders_combined_filters(client, admin_jwt, sample_orders):
    """多条件组合过滤。"""
    # sea + FOB → 应该只有第一条
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&transport_mode=sea&trade_term=FOB",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["transport_mode"] == "sea"
        assert item["trade_term"] == "FOB"


def test_search_orders_by_sales_person(client, admin_jwt, sample_orders, admin_user_id):
    """按销售人员过滤。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&sales_person_id={admin_user_id}",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    # 前3个订单有 sales_person_id=admin_user.id
    assert all(item["sales_person_id"] == admin_user_id for item in data["items"])


def test_search_orders_by_date_range(client, admin_jwt, sample_orders):
    """按创建日期范围过滤。"""
    from datetime import date
    today = date.today().isoformat()
    yesterday = (date.today()).isoformat()  # same day since orders created just now
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&date_from={yesterday}&date_to={today}",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    # All sample orders created today
    assert data["total"] >= 1


def test_search_orders_invalid_transport_mode(client, admin_jwt):
    """无效运输方式返回 422。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&transport_mode=spaceship",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 422


def test_search_orders_invalid_trade_term(client, admin_jwt):
    """无效贸易条款返回 422。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=&trade_term=INVALID",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 422


def test_search_orders_response_fields(client, admin_jwt, sample_orders):
    """验证响应包含所有高级字段。"""
    resp = client.get(
        f"{SEARCH_ORDERS_PREFIX}?q=ADV-TEST-0001",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    if data["items"]:
        item = data["items"][0]
        assert "order_no" in item
        assert "status" in item
        assert "transport_mode" in item
        assert "trade_term" in item
        assert "port_of_loading" in item
        assert "port_of_discharge" in item
        assert "etd" in item
        assert "eta" in item
        assert "container_type" in item
        assert "container_count" in item
        assert "total_weight" in item
        assert "sales_person_id" in item


# ─── 报表导出权限测试 ────────────────────────────────────

def test_export_requires_auth(client):
    """未认证用户不能导出报表。"""
    resp = client.get(f"{EXPORT_PREFIX}/customer_revenue")
    assert resp.status_code in (401, 403)


def test_admin_can_export_excel(client, admin_jwt):
    """ADMIN 可以导出 Excel。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/monthly_summary",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in resp.headers.get("content-type", "")


def test_viewer_cannot_export_excel(client, viewer_jwt):
    """VIEWER 不能导出 Excel（无 reports:export 权限）。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/monthly_summary",
        headers=_auth_headers(viewer_jwt),
    )
    assert resp.status_code == 403


def test_sales_can_export_allowed_reports(client, sales_jwt):
    """SALES 只能导出允许的报表类型。"""
    # customer_revenue — 允许
    resp = client.get(
        f"{EXPORT_PREFIX}/customer_revenue",
        headers=_auth_headers(sales_jwt),
    )
    assert resp.status_code == 200

    # monthly_summary — 允许
    resp = client.get(
        f"{EXPORT_PREFIX}/monthly_summary",
        headers=_auth_headers(sales_jwt),
    )
    assert resp.status_code == 200


def test_sales_cannot_export_profit(client, sales_jwt):
    """SALES 不能导出利润分析报表。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/profit_analysis",
        headers=_auth_headers(sales_jwt),
    )
    assert resp.status_code == 403


def test_sales_cannot_export_operator_performance(client, sales_jwt):
    """SALES 不能导出操作员绩效报表。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/operator_performance",
        headers=_auth_headers(sales_jwt),
    )
    assert resp.status_code == 403


def test_operator_can_export_allowed_reports(client, operator_jwt):
    """OPERATOR 只能导出允许的报表类型。"""
    # route_volume — 允许
    resp = client.get(
        f"{EXPORT_PREFIX}/route_volume",
        headers=_auth_headers(operator_jwt),
    )
    assert resp.status_code == 200

    # monthly_summary — 允许
    resp = client.get(
        f"{EXPORT_PREFIX}/monthly_summary",
        headers=_auth_headers(operator_jwt),
    )
    assert resp.status_code == 200


def test_operator_cannot_export_customer_revenue(client, operator_jwt):
    """OPERATOR 不能导出客户收入报表。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/customer_revenue",
        headers=_auth_headers(operator_jwt),
    )
    assert resp.status_code == 403


def test_export_with_date_range(client, admin_jwt):
    """带日期参数的导出正常。"""
    from datetime import date, timedelta
    start = (date.today() - timedelta(days=90)).isoformat()
    end = date.today().isoformat()
    resp = client.get(
        f"{EXPORT_PREFIX}/customer_revenue?start_date={start}&end_date={end}",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200


def test_export_filename_encoding(client, admin_jwt):
    """导出文件名包含 UTF-8 编码的中文名。"""
    resp = client.get(
        f"{EXPORT_PREFIX}/monthly_summary",
        headers=_auth_headers(admin_jwt),
    )
    assert resp.status_code == 200
    cd = resp.headers.get("content-disposition", "")
    assert "filename*=" in cd or "filename=" in cd


# ─── 权限矩阵验证 ────────────────────────────────────────

def test_permission_matrix_export():
    """验证 has_permission 对 reports:export 的匹配。"""
    from app.core.permissions import get_permissions
    from app.models.user import UserRole

    for role in UserRole:
        perms = get_permissions(role)
        if role in (UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.FINANCE):
            assert "reports:*" in perms, f"{role} should have reports:*"
        elif role == UserRole.SALES:
            assert "reports:export:sales" in perms
        elif role == UserRole.OPERATOR:
            assert "reports:export:operations" in perms
        elif role == UserRole.VIEWER:
            export_perms = [p for p in perms if "export" in p]
            assert len(export_perms) == 0, f"VIEWER should have no export permissions"
