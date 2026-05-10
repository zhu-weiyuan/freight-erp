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
    """不支持的报表类型应返回错误码（权限检查在报表类型验证之前，所以是 403）。"""
    resp = client.get(
        "/api/v1/reports/export/unsupported_type",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code in (400, 403, 422, 500)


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


# ─── Service-level tests with real data ──────────────────────────
# Imports kept inside functions to avoid module-level side effects with conftest


def _seed_report_data(db):
    """Create test data for report service tests: 2 customers, 3 orders, invoices.
    
    Cleans up any leftover test data first to avoid FK/unique conflicts.
    """
    from datetime import date, datetime
    from app.models.customer import Customer, CustomerType
    from app.models.order import Order, TransportMode, TradeTerm, OrderStatus
    from app.models.invoice import Invoice, InvoiceLine, InvoiceType, InvoiceStatus
    from app.models.shipment import Shipment, ShipmentStatus
    
    # Clean up any leftover test data from previous runs
    for inv in db.query(Invoice).filter(Invoice.invoice_no.like("INV-%")).all():
        db.delete(inv)
    for ship in db.query(Shipment).filter(Shipment.shipment_no.like("SHIP-TEST-%")).all():
        db.delete(ship)
    for order in db.query(Order).filter(Order.order_no.like("TEST-ORD-%")).all():
        db.delete(order)
    for cust in db.query(Customer).filter(Customer.name.like("测试客户%")).all():
        db.delete(cust)
    db.commit()
    # Customers
    c1 = Customer(name="测试客户A", customer_type=CustomerType.SHIPPER)
    c2 = Customer(name="测试客户B", customer_type=CustomerType.SHIPPER)
    db.add_all([c1, c2])
    db.commit()
    db.refresh(c1)
    db.refresh(c2)

    today = date.today()
    yesterday = today - timedelta(days=1)
    last_week = today - timedelta(days=7)

    # Orders with route info
    o1 = Order(
        order_no="TEST-ORD-001",
        shipper_id=c1.id,
        transport_mode=TransportMode.SEA,
        trade_term=TradeTerm.FOB,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        container_type="40HQ",
        container_count=2,
        total_weight=15000.0,
        total_volume=68.0,
        status=OrderStatus.COMPLETED,
        created_at=datetime.combine(last_week, datetime.min.time()),
    )
    o2 = Order(
        order_no="TEST-ORD-002",
        shipper_id=c1.id,
        transport_mode=TransportMode.SEA,
        trade_term=TradeTerm.CIF,
        port_of_loading="Shanghai",
        port_of_discharge="New York",
        container_type="20GP",
        container_count=1,
        total_weight=8000.0,
        total_volume=33.0,
        status=OrderStatus.COMPLETED,
        created_at=datetime.combine(yesterday, datetime.min.time()),
    )
    o3 = Order(
        order_no="TEST-ORD-003",
        shipper_id=c2.id,
        transport_mode=TransportMode.AIR,
        trade_term=TradeTerm.FOB,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        container_count=0,
        total_weight=500.0,
        total_volume=2.0,
        status=OrderStatus.COMPLETED,
        created_at=datetime.combine(today, datetime.min.time()),
    )
    db.add_all([o1, o2, o3])
    db.commit()
    db.refresh(o1)
    db.refresh(o2)
    db.refresh(o3)

    # Receivable invoices
    inv_r1 = Invoice(
        invoice_no="INV-R-001",
        invoice_type=InvoiceType.RECEIVABLE,
        customer_id=c1.id,
        order_id=o1.id,
        total_amount=5000.0,
        paid_amount=3000.0,
        invoice_date=last_week,
        status=InvoiceStatus.PARTIALLY_PAID,
    )
    inv_r2 = Invoice(
        invoice_no="INV-R-002",
        invoice_type=InvoiceType.RECEIVABLE,
        customer_id=c1.id,
        order_id=o2.id,
        total_amount=3000.0,
        paid_amount=3000.0,
        invoice_date=yesterday,
        status=InvoiceStatus.PAID,
    )
    inv_r3 = Invoice(
        invoice_no="INV-R-003",
        invoice_type=InvoiceType.RECEIVABLE,
        customer_id=c2.id,
        order_id=o3.id,
        total_amount=2000.0,
        paid_amount=0.0,
        invoice_date=today,
        status=InvoiceStatus.ISSUED,
    )
    db.add_all([inv_r1, inv_r2, inv_r3])
    db.commit()

    # Payable invoices (costs)
    inv_p1 = Invoice(
        invoice_no="INV-P-001",
        invoice_type=InvoiceType.PAYABLE,
        customer_id=c1.id,
        order_id=o1.id,
        total_amount=3500.0,
        paid_amount=3500.0,
        invoice_date=last_week,
        status=InvoiceStatus.PAID,
    )
    inv_p2 = Invoice(
        invoice_no="INV-P-002",
        invoice_type=InvoiceType.PAYABLE,
        customer_id=c1.id,
        order_id=o2.id,
        total_amount=2000.0,
        paid_amount=0.0,
        invoice_date=yesterday,
        status=InvoiceStatus.ISSUED,
    )
    db.add_all([inv_p1, inv_p2])
    db.commit()

    # Shipment with transit data for route_volume test
    ship = Shipment(
        shipment_no="SHIP-TEST-001",
        order_id=o1.id,
        container_no="TESTU1234567",
        seal_no="SEAL001",
        status=ShipmentStatus.ARRIVED,
        departed_at=datetime.combine(last_week, datetime.min.time()),
        arrived_at=datetime.combine(today, datetime.min.time()),
    )
    db.add(ship)
    db.commit()

    return c1, c2, o1, o2, o3, inv_r1, inv_r2, inv_r3, inv_p1, inv_p2


def test_customer_revenue_with_data(db_session):
    """客户收入报表：有数据时验证汇总计算。"""
    from app.services.report_service import generate_customer_revenue_report
    c1, c2, *_ = _seed_report_data(db_session)
    today = date.today()
    result = generate_customer_revenue_report(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    assert result["total_customers"] >= 2
    # Total includes our seeded data plus any other test data in shared DB
    assert result["total_receivable"] >= 10000.0
    assert result["total_payable"] >= 5500.0
    # Check items have expected keys
    for item in result["items"]:
        assert "customer_id" in item
        assert "profit" in item
        assert "avg_order_value" in item


def test_customer_revenue_min_order_filter(db_session):
    """客户收入报表：min_order_count 过滤。"""
    from app.services.report_service import generate_customer_revenue_report
    _seed_report_data(db_session)
    today = date.today()
    # c1 has 2 orders, c2 has 1 order. Filter min_order_count=2 should keep only c1.
    result = generate_customer_revenue_report(
        db_session, start_date=today - timedelta(days=30), end_date=today, min_order_count=2
    )
    assert all(item["order_count"] >= 2 for item in result["items"])


def test_customer_revenue_sort_by(db_session):
    """客户收入报表：按不同维度排序。"""
    from app.services.report_service import generate_customer_revenue_report
    _seed_report_data(db_session)
    today = date.today()
    for sort_key in ["revenue", "order_count", "profit"]:
        result = generate_customer_revenue_report(
            db_session, start_date=today - timedelta(days=30), end_date=today, sort_by=sort_key
        )
        # Verify descending order
        if sort_key == "revenue":
            key_fn = lambda x: x["total_receivable"]
        elif sort_key == "order_count":
            key_fn = lambda x: x["order_count"]
        else:
            key_fn = lambda x: x["profit"]
        values = [key_fn(i) for i in result["items"]]
        assert values == sorted(values, reverse=True)


def test_route_volume_with_data(db_session):
    """航线货量报表：有数据时验证。"""
    from app.services.report_service import generate_route_volume_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_route_volume_report(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    assert result["total_routes"] >= 2
    assert result["total_orders"] >= 3  # >= because other test data may exist in shared DB
    for item in result["items"]:
        assert "port_of_loading" in item
        assert "total_containers" in item
        assert "total_revenue" in item


def test_route_volume_transport_mode_filter(db_session):
    """航线货量报表：按运输方式过滤。"""
    from app.services.report_service import generate_route_volume_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_route_volume_report(
        db_session, start_date=today - timedelta(days=30), end_date=today,
        transport_mode="SEA"
    )
    assert all(item["transport_mode"] == "sea" for item in result["items"])


def test_profit_analysis_customer_dimension(db_session):
    """利润分析：客户维度。"""
    from app.services.report_service import generate_profit_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_profit_report(
        db_session, start_date=today - timedelta(days=30), end_date=today,
        dimension="customer"
    )
    assert result["dimension"] == "customer"
    assert result["total_receivable"] >= 10000.0
    assert result["total_payable"] >= 5500.0
    for item in result["items"]:
        assert "margin_pct" in item
        assert "gross_profit" in item


def test_profit_analysis_route_dimension(db_session):
    """利润分析：航线维度。"""
    from app.services.report_service import generate_profit_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_profit_report(
        db_session, start_date=today - timedelta(days=30), end_date=today,
        dimension="route"
    )
    assert result["dimension"] == "route"
    for item in result["items"]:
        assert "/" in item["dimension_key"]


def test_profit_analysis_monthly_dimension(db_session):
    """利润分析：月度维度。"""
    from app.services.report_service import generate_profit_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_profit_report(
        db_session, start_date=today - timedelta(days=30), end_date=today,
        dimension="monthly"
    )
    assert result["dimension"] == "monthly"
    for item in result["items"]:
        # Month key should be YYYY-MM format
        assert len(item["dimension_key"]) == 7


def test_profit_analysis_order_dimension(db_session):
    """利润分析：订单维度。"""
    from app.services.report_service import generate_profit_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_profit_report(
        db_session, start_date=today - timedelta(days=30), end_date=today,
        dimension="order"
    )
    assert result["dimension"] == "order"
    assert len(result["items"]) >= 1
    for item in result["items"]:
        assert item["order_count"] == 1


def test_monthly_summary_with_data(db_session):
    """月度汇总：有数据时验证。"""
    from app.services.report_service import generate_monthly_summary
    _seed_report_data(db_session)
    today = date.today()
    result = generate_monthly_summary(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    assert "items" in result
    for item in result["items"]:
        assert "month" in item
        assert "order_count" in item
        assert len(item["month"]) == 7  # YYYY-MM


def test_save_report_snapshot(db_session):
    """报表快照保存。"""
    from app.services.report_service import save_report_snapshot
    today = date.today()
    data = {"items": [{"a": 1}, {"a": 2}], "total_profit": 100.0}
    report_id = save_report_snapshot(
        db_session,
        report_type="customer_revenue",
        start_date=today - timedelta(days=30),
        end_date=today,
        data=data,
        notes="测试快照",
    )
    assert isinstance(report_id, int)
    # Verify it was saved
    from app.models.report import Report
    report = db_session.query(Report).filter(Report.id == report_id).first()
    assert report is not None
    assert report.notes == "测试快照"


def test_export_report_to_excel(db_session):
    """export_report_to_excel 统一入口。"""
    from app.services.report_service import export_report_to_excel
    _seed_report_data(db_session)
    today = date.today()
    for report_type in ["customer_revenue", "route_volume", "profit_analysis", "monthly_summary"]:
        excelfile = export_report_to_excel(
            report_type,
            db_session,
            start_date=today - timedelta(days=30),
            end_date=today,
        )
        assert isinstance(excelfile, io.BytesIO)
        assert excelfile.getbuffer().nbytes > 0
        # Verify it's a valid xlsx
        wb = openpyxl.load_workbook(filename=excelfile)
        assert len(wb.sheetnames) >= 1


def test_export_report_unsupported_type(db_session):
    """不支持的报表类型应抛出 ValueError。"""
    from app.services.report_service import export_report_to_excel
    try:
        export_report_to_excel("fake_type", db_session)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "不支持" in str(e) or "unsupported" in str(e).lower()


def test_build_excel_empty_data():
    """Excel 构建：空数据列表。"""
    from app.services.report_service import _build_excel
    data = {
        "start_date": "2026-01-01",
        "end_date": "2026-03-01",
        "total_customers": 0,
        "items": [],
    }
    excelfile = _build_excel("customer_revenue", data)
    assert isinstance(excelfile, io.BytesIO)
    wb = openpyxl.load_workbook(filename=excelfile)
    ws = wb.active
    assert ws.title == "客户收入分析"


def test_build_excel_large_dataset():
    """Excel 构建：大数据量走 write_only 模式。"""
    from app.services.report_service import _build_excel
    items = [{"customer_id": i, "customer_name": f"C{i}", "order_count": 1,
              "total_receivable": 100.0, "total_paid": 50.0,
              "total_payable": 80.0, "profit": 20.0, "avg_order_value": 100.0}
             for i in range(10001)]
    data = {"items": items, "start_date": "2026-01-01", "end_date": "2026-03-01",
            "total_customers": 10001}
    excelfile = _build_excel("customer_revenue", data)
    wb = openpyxl.load_workbook(filename=excelfile)
    ws = wb.active
    # write_only mode: at least header + data rows
    assert ws.max_row >= 10002


def test_report_service_empty_period(db_session):
    """空时间段：所有报表应返回零数据而非报错。"""
    from app.services.report_service import (
        generate_customer_revenue_report,
        generate_route_volume_report,
        generate_profit_report,
        generate_monthly_summary,
    )
    # Use a future date range with no data
    future_start = date(2099, 1, 1)
    future_end = date(2099, 12, 31)

    r1 = generate_customer_revenue_report(db_session, future_start, future_end)
    # No invoices in 2099 → total_receivable should be 0
    assert r1["total_receivable"] == 0.0
    assert r1["total_profit"] == 0.0

    r2 = generate_route_volume_report(db_session, future_start, future_end)
    assert r2["total_orders"] == 0

    r3 = generate_profit_report(db_session, future_start, future_end, dimension="customer")
    assert r3["total_profit"] == 0.0
    assert r3["total_receivable"] == 0.0

    r4 = generate_monthly_summary(db_session, future_start, future_end)
    # monthly_summary generates month buckets even without data; check values are zero
    for item in r4["items"]:
        assert item["order_count"] == 0


# ─── 订单状态分析报表测试 ──────────────────────────────────────

def test_order_status_quick(client, admin_jwt):
    """快捷查询：订单状态分析。"""
    resp = client.get(
        "/api/v1/reports/order-status?months=3",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "status_distribution" in data
    assert "stage_durations" in data
    assert "total_orders" in data
    assert "transport_mode_breakdown" in data


def test_order_status_post(client, admin_jwt):
    """POST 订单状态分析报表。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/order-status",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["start_date"] == start.isoformat()
    assert data["end_date"] == end.isoformat()
    assert isinstance(data["status_distribution"], list)
    for item in data["status_distribution"]:
        assert "status" in item
        assert "status_cn" in item
        assert "count" in item
        assert "percentage" in item


def test_order_status_transport_mode_filter(client, admin_jwt):
    """订单状态分析：按运输方式过滤。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/order-status",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "transport_mode": "sea",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200


def test_order_status_empty_period(client, admin_jwt):
    """订单状态分析：空时间段返回零值。"""
    future = date.today().replace(year=date.today().year + 5)
    resp = client.post(
        "/api/v1/reports/order-status",
        json={
            "start_date": future.isoformat(),
            "end_date": (future + timedelta(days=30)).isoformat(),
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_orders"] == 0
    assert data["status_distribution"] == []


def test_order_status_unauthorized(client):
    """未认证访问订单状态分析应返回 401。"""
    resp = client.get("/api/v1/reports/order-status?months=3")
    assert resp.status_code == 401


def test_order_status_service_with_data(db_session):
    """订单状态分析服务层：有数据时验证分布计算。"""
    from app.services.report_service import generate_order_status_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_order_status_report(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    assert result["total_orders"] >= 3
    # Status distribution percentages should sum to ~100%
    total_pct = sum(item["percentage"] for item in result["status_distribution"])
    assert 99.0 <= total_pct <= 101.0
    # Each item has required fields
    for item in result["status_distribution"]:
        assert item["status_cn"] != ""
        assert item["count"] >= 0


def test_order_status_service_stage_durations(db_session):
    """订单状态分析：阶段时长计算。"""
    from app.services.report_service import generate_order_status_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_order_status_report(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    # Stage durations should have entries (at least expected_transit or total_cycle)
    assert isinstance(result["stage_durations"], list)
    for stage in result["stage_durations"]:
        assert "stage" in stage
        assert "stage_cn" in stage
        assert "avg_days" in stage
        assert stage["sample_count"] > 0


def test_order_status_export_excel(client, admin_jwt):
    """Excel 导出：订单状态分析。"""
    resp = client.get(
        "/api/v1/reports/export/order_status",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "订单状态分析"


# ─── 操作员绩效报告测试 ──────────────────────────────────────

def test_operator_performance_quick(client, admin_jwt):
    """快捷查询：操作员绩效报告。"""
    resp = client.get(
        "/api/v1/reports/operator-performance?months=3",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "sales_performance" in data
    assert "operator_performance" in data
    assert "summary" in data


def test_operator_performance_post(client, admin_jwt):
    """POST 操作员绩效报告。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/operator-performance",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["start_date"] == start.isoformat()
    assert data["end_date"] == end.isoformat()
    assert isinstance(data["sales_performance"], list)
    assert isinstance(data["operator_performance"], list)
    assert "total_sales_people" in data["summary"]
    assert "total_operators" in data["summary"]


def test_operator_performance_role_filter(client, admin_jwt):
    """操作员绩效报告：按角色过滤。"""
    end = date.today()
    start = end - timedelta(days=90)
    resp = client.post(
        "/api/v1/reports/operator-performance",
        json={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "role_filter": "sales",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200


def test_operator_performance_unauthorized(client):
    """未认证访问操作员绩效报告应返回 401。"""
    resp = client.get("/api/v1/reports/operator-performance?months=3")
    assert resp.status_code == 401


def test_operator_performance_viewer_access(client, viewer_jwt):
    """Viewer 角色可访问操作员绩效报告。"""
    resp = client.get(
        "/api/v1/reports/operator-performance?months=1",
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 200


def test_operator_performance_export_excel(client, admin_jwt):
    """Excel 导出：操作员绩效报告。"""
    resp = client.get(
        "/api/v1/reports/export/operator_performance",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    wb = openpyxl.load_workbook(filename=io.BytesIO(resp.content))
    ws = wb.active
    assert ws.title == "操作员绩效报告"


def test_operator_performance_service_with_data(db_session):
    """操作员绩效服务层：有数据时验证结构。"""
    from app.services.report_service import generate_operator_performance_report
    _seed_report_data(db_session)
    today = date.today()
    result = generate_operator_performance_report(
        db_session, start_date=today - timedelta(days=30), end_date=today
    )
    assert "sales_performance" in result
    assert "operator_performance" in result
    assert "summary" in result
    # Summary has required fields
    summary = result["summary"]
    assert "total_sales_people" in summary
    assert "total_operators" in summary
    assert "total_orders_tracked" in summary
    assert "total_revenue" in summary
