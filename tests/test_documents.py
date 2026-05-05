"""Document management API tests."""
import pytest


def _auth_headers(admin_jwt):
    return {"Authorization": "Bearer " + admin_jwt}


def test_generate_bl_pdf(client, admin_jwt):
    """Generate Bill of Lading PDF (English)."""
    payload = {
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
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 200
    data = resp.json()
    assert "filename" in data
    assert data["content_length"] > 0


def test_generate_bl_pdf_chinese(client, admin_jwt):
    """Generate Bill of Lading PDF (Chinese)."""
    payload = {
        "doc_type": "bill_of_lading",
        "language": "zh",
        "data": {
            "bl_no": "BL-20260505-001",
            "shipper": "Test Shipper Co.",
            "consignee": "Test Consignee Ltd.",
            "notify_party": "Notify Party Inc.",
            "vessel": "Test Vessel",
            "voyage": "2401E",
            "pol": "Shanghai, CN",
            "pod": "Los Angeles, US",
            "container_no": "MSKU1234567",
            "seal_no": "SEAL001",
            "cargo_description": "Test cargo",
            "total_weight": 5000,
            "total_volume": 35.5,
            "piece_count": 200,
        },
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 200
    data = resp.json()
    assert data["content_length"] > 0


def test_generate_packing_list_pdf(client, admin_jwt):
    """Generate Packing List PDF."""
    payload = {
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
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 200


def test_generate_invoice_pdf(client, admin_jwt):
    """Generate Commercial Invoice PDF."""
    payload = {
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
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 200


def test_generate_customs_declaration_pdf(client, admin_jwt):
    """Generate Customs Declaration PDF."""
    payload = {
        "doc_type": "customs_declaration",
        "language": "zh",
        "data": {
            "ref_no": "CD-20260505-001",
            "date": "2026-05-05",
            "principal_name": "Test Company",
            "broker_name": "Test Broker",
            "hs_code": "8542.31",
            "declared_value": 50000.0,
            "trade_country": "China",
            "goods": [
                {"description": "IC chips", "hs_code": "8542.31", "quantity": 1000, "unit_price": 50.0, "total": 50000.0, "origin": "China"},
            ],
        },
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 200


def test_generate_unsupported_type(client, admin_jwt):
    """Unsupported document type returns 400."""
    payload = {
        "doc_type": "certificate_of_origin",
        "language": "en",
        "data": {},
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code in (400, 422)


def test_generate_invalid_language(client, admin_jwt):
    """Invalid language parameter returns 422."""
    payload = {
        "doc_type": "bill_of_lading",
        "language": "ja",
        "data": {"bl_no": "X"},
    }
    resp = client.post("/api/v1/documents/generate", json=payload, headers=_auth_headers(admin_jwt))
    assert resp.status_code == 422
