"""数据分析报表测试。"""
from datetime import date, timedelta


def test_customer_revenue_quick(client, admin_jwt):
    """快捷查询：客户收入分析（最近3个月，无数据也应返回空列表）。"""
    resp = client.get(
        "/api/v1/reports/customer-revenue?months=3",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total_customers" in data
    assert "total_receivable" in data


def test_customer_revenue_post(client, admin_jwt):
    """POST 客户收入分析报表。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/customer-revenue",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "min_order_count": 0,
            "sort_by": "revenue",
            "limit": 50,
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["start_date"] == start.isoformat()
    assert data["end_date"] == end.isoformat()
    assert isinstance(data["items"], list)


def test_route_volume_quick(client, admin_jwt):
    """快捷查询：航线货量分析。"""
    resp = client.get(
        "/api/v1/reports/route-volume?months=3",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total_routes" in data


def test_route_volume_post(client, admin_jwt):
    """POST 航线货量分析报表。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/route-volume",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "sort_by": "volume",
            "limit": 50,
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["items"], list)


def test_profit_quick(client, admin_jwt):
    """快捷查询：利润分析。"""
    resp = client.get(
        "/api/v1/reports/profit?months=3&dimension=customer",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total_profit" in data
    assert data["dimension"] == "customer"


def test_profit_post(client, admin_jwt):
    """POST 利润分析报表。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/profit",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "dimension": "route",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["dimension"] == "route"


def test_monthly_summary_quick(client, admin_jwt):
    """快捷查询：月度汇总。"""
    resp = client.get(
        "/api/v1/reports/monthly-summary?months=6",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data


def test_monthly_summary_post(client, admin_jwt):
    """POST 月度汇总报表。"""
    end = date.today()
    start = end - timedelta(days=180)
    resp = client.post(
        "/api/v1/reports/monthly-summary",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["start_date"] == start.isoformat()


def test_reports_unauthorized(client):
    """未认证访问报表端点应返回 401。"""
    resp = client.get("/api/v1/reports/customer-revenue?months=3")
    assert resp.status_code == 401


def test_reports_viewer_access(client, viewer_jwt):
    """Viewer 角色可访问报表（reports:read 权限）。"""
    resp = client.get(
        "/api/v1/reports/monthly-summary?months=1",
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 200
