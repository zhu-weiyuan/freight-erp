"""数据分析报表测试。"""
import io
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


# ─── Excel 导出测试 ──────────────────────────────────────────────

import openpyxl

def test_export_customer_revenue(client, admin_jwt):
    """Excel 导出：客户收入分析。"""
    resp = client.get(
        "/api/v1/reports/export/customer_revenue",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in resp.headers["content-type"]
    # 能解析为 xlsx
    wb = openpyxl.load_workbook(filename=io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "客户收入分析"
    # 标题行包含报表名
    assert "客户收入分析" in str(ws.cell(row=1, column=1).value)

import io as _io

def test_export_route_volume(client, admin_jwt):
    """Excel 导出：航线货量分析。"""
    resp = client.get(
        "/api/v1/reports/export/route_volume",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=_io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "航线货量分析"


def test_export_profit_analysis(client, admin_jwt):
    """Excel 导出：利润分析。"""
    resp = client.get(
        "/api/v1/reports/export/profit_analysis?dimension=customer",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=_io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "利润分析"


def test_export_monthly_summary(client, admin_jwt):
    """Excel 导出：月度业务汇总。"""
    resp = client.get(
        "/api/v1/reports/export/monthly_summary",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=_io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "月度业务汇总"


def test_export_unsupported_type(client, admin_jwt):
    """不支持的报表类型应返回 422/500。"""
    resp = client.get(
        "/api/v1/reports/export/unsupported_type",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code in (400, 422, 500)


def test_export_unauthorized(client):
    """未认证访问 Excel 导出应返回 401。"""
    resp = client.get("/api/v1/reports/export/customer_revenue")
    assert resp.status_code == 401


def test_export_with_date_range(client, admin_jwt):
    """带日期范围的 Excel 导出。"""
    from datetime import date, timedelta
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.get(
        f"/api/v1/reports/export/customer_revenue?start_date={start.isoformat()}&end_date={end.isoformat()}",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=_io.BytesIO(resp.content))
    ws = wb.active
    # 标题行包含报表名称和日期范围
    title_cell = str(ws.cell(row=1, column=1).value or "")
    assert "客户收入分析" in title_cell
    # 标题行第二列包含日期范围（合并单元格后值在第一列）
    # 验证报表内容正确生成（有数据行）
    assert ws.max_row >= 3


def test_export_content_disposition(client, admin_jwt):
    """Content-Disposition 头包含文件名（ASCII + UTF-8 encoded）。"""
    resp = client.get(
        "/api/v1/reports/export/customer_revenue",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    cd = resp.headers.get("content-disposition", "")
    assert "attachment" in cd
    assert ".xlsx" in cd
    assert "customer_revenue" in cd or "UTF-8" in cd
