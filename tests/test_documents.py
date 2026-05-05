"""单证管理 API 测试。"""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_generate_bl_pdf(client):
    """生成提单 PDF（英文）。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "bill_of_lading",
        "language": "en",
        "data": {
            "bl_no": "BL-20260505-001",
            "shipper": "Test Shipper Co.",
            "consignee": "Test Consignee Ltd.",
            "notify_party": "Notify Party Inc.",
            "vessel": "COSCO SHANGHAI",
            "voyage": "2401E",
            "pol": "Shanghai, CN",
            "pod": "Los Angeles, US",
            "container_no": "MSKU1234567",
            "seal_no": "SEAL001",
            "cargo_description": "Electronic components\nPCBs and connectors",
            "total_weight": 5000,
            "total_volume": 35.5,
            "piece_count": 200,
        },
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "filename" in data
    assert data["content_length"] > 0


def test_generate_bl_pdf_chinese(client):
    """生成提单 PDF（中文）。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "bill_of_lading",
        "language": "zh",
        "data": {
            "bl_no": "BL-20260505-001",
            "shipper": "测试发货人公司",
            "consignee": "测试收货人有限公司",
            "notify_party": "通知方公司",
            "vessel": "中远上海轮",
            "voyage": "2401E",
            "pol": "上海, 中国",
            "pod": "洛杉矶, 美国",
            "container_no": "MSKU1234567",
            "seal_no": "SEAL001",
            "cargo_description": "电子元件\nPCB板及连接器",
            "total_weight": 5000,
            "total_volume": 35.5,
            "piece_count": 200,
        },
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["content_length"] > 0


def test_generate_packing_list_pdf(client):
    """生成装箱单 PDF。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "packing_list",
        "language": "en",
        "data": {
            "packing_no": "PL-20260505-001",
            "date": "2026-05-05",
            "shipper": "Test Shipper Co.",
            "consignee": "Test Consignee Ltd.",
            "pol": "Shanghai, CN",
            "pod": "Los Angeles, US",
            "vessel": "COSCO SHANGHAI",
            "voyage": "2401E",
            "containers": [
                {"container_no": "MSKU1234567", "seal_no": "SEAL001", "type": "40HQ", "description": "Electronics", "pieces": 100, "weight": 2500.0, "volume": 17.5},
                {"container_no": "MSKU7654321", "seal_no": "SEAL002", "type": "20GP", "description": "Accessories", "pieces": 50, "weight": 1200.0, "volume": 8.0},
            ],
        },
    })
    assert resp.status_code == 200


def test_generate_invoice_pdf(client):
    """生成商业发票 PDF。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "commercial_invoice",
        "language": "en",
        "data": {
            "invoice_no": "CI-20260505-001",
            "company_name": "FreightFlow Co.",
            "customer_name": "Test Customer Ltd.",
            "currency": "USD",
            "lines": [
                {"description": "Ocean Freight", "quantity": 1, "unit_price": 2500.0, "amount": 2500.0},
                {"description": "THC (Origin)", "quantity": 1, "unit_price": 350.0, "amount": 350.0},
            ],
            "total": 2850.0,
        },
    })
    assert resp.status_code == 200


def test_generate_customs_declaration_pdf(client):
    """生成报关委托书 PDF。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "customs_declaration",
        "language": "zh",
        "data": {
            "ref_no": "CD-20260505-001",
            "date": "2026-05-05",
            "principal_name": "测试进出口公司",
            "broker_name": "XX报关行",
            "hs_code": "8542.31",
            "declared_value": 50000.0,
            "trade_country": "中国",
            "goods": [
                {"description": "集成电路", "hs_code": "8542.31", "quantity": 1000, "unit_price": 50.0, "total": 50000.0, "origin": "中国"},
            ],
        },
    })
    assert resp.status_code == 200


def test_generate_unsupported_type(client):
    """不支持的单证类型返回 400。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "certificate_of_origin",
        "language": "en",
        "data": {},
    })
    assert resp.status_code == 400


def test_generate_invalid_language(client):
    """无效语言参数返回 422。"""
    resp = client.post("/api/v1/documents/generate", json={
        "doc_type": "bill_of_lading",
        "language": "ja",
        "data": {"bl_no": "X"},
    })
    assert resp.status_code == 422
