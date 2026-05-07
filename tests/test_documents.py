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


# ─── CRUD API Tests ────────────────────────────────────────────────

DOCUMENTS_PREFIX = "/api/v1/documents"


def _doc_headers(jwt):
    return {"Authorization": f"Bearer {jwt}"}


def test_list_documents_empty(client, admin_jwt):
    """List documents returns empty list when no docs exist."""
    resp = client.get(f"{DOCUMENTS_PREFIX}/", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 0


def test_create_document(client, admin_jwt):
    """Create a bill of lading document."""
    payload = {
        "doc_type": "bill_of_lading",
        "title": "Test B/L Document",
        "shipper_name": "Shanghai Export Co.",
        "consignee_name": "LA Import Inc.",
        "port_of_loading": "Shanghai",
        "port_of_discharge": "Los Angeles",
        "vessel_name": "COSCO SHANGHAI",
        "voyage_no": "2401E",
        "container_no": "MSKU1234567",
        "seal_no": "SEAL001",
        "cargo_description": "Electronic components",
        "total_pieces": 200,
        "total_weight": 5000.0,
        "total_volume": 35.5,
    }
    resp = client.post(f"{DOCUMENTS_PREFIX}/", json=payload, headers=_doc_headers(admin_jwt))
    assert resp.status_code == 201
    data = resp.json()
    assert data["doc_type"] == "bill_of_lading"
    assert data["status"] == "draft"
    assert data["doc_no"].startswith("BL-")  # Format: BL-YYYYMMDDHHMMSS-XXXXXX
    assert data["title"] == "Test B/L Document"


def test_get_document(client, admin_jwt):
    """Get a single document by ID."""
    # Create first
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "packing_list", "title": "PL Test"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    # Get
    resp = client.get(f"{DOCUMENTS_PREFIX}/{doc_id}", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == doc_id
    assert data["title"] == "PL Test"


def test_get_document_not_found(client, admin_jwt):
    """Get non-existent document returns 404."""
    resp = client.get(f"{DOCUMENTS_PREFIX}/99999", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 404


def test_update_document(client, admin_jwt):
    """Update document title and status."""
    # Create
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "commercial_invoice", "title": "Original Title"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    # Update title
    resp = client.put(
        f"{DOCUMENTS_PREFIX}/{doc_id}",
        json={"title": "Updated Title", "notes": "Updated notes"},
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Updated Title"
    assert data["notes"] == "Updated notes"


def test_update_document_not_found(client, admin_jwt):
    """Update non-existent document returns 404."""
    resp = client.put(
        f"{DOCUMENTS_PREFIX}/99999",
        json={"title": "Nope"},
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 404


def test_delete_document(client, admin_jwt):
    """Delete a document."""
    # Create
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "other", "title": "To Delete"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    # Delete
    resp = client.delete(f"{DOCUMENTS_PREFIX}/{doc_id}", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 204

    # Verify gone
    resp = client.get(f"{DOCUMENTS_PREFIX}/{doc_id}", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 404


def test_delete_document_not_found(client, admin_jwt):
    """Delete non-existent document returns 404."""
    resp = client.delete(f"{DOCUMENTS_PREFIX}/99999", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 404


def test_list_documents_with_filters(client, admin_jwt):
    """Filter documents by doc_type and status."""
    # Create two different types
    client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "bill_of_lading", "title": "BL Filter Test"},
        headers=_doc_headers(admin_jwt),
    )
    client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "packing_list", "title": "PL Filter Test"},
        headers=_doc_headers(admin_jwt),
    )

    # Filter by doc_type
    resp = client.get(
        f"{DOCUMENTS_PREFIX}/?doc_type=bill_of_lading",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(d["doc_type"] == "bill_of_lading" for d in data)

    # Filter by status
    resp = client.get(
        f"{DOCUMENTS_PREFIX}/?status_filter=draft",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(d["status"] == "draft" for d in data)


def test_confirm_document(client, admin_jwt):
    """Confirm a document (DRAFT → GENERATED → CONFIRMED flow)."""
    # Create
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "bill_of_lading", "title": "Confirm Me"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    # Cannot confirm a draft — must be GENERATED first
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/{doc_id}/confirm",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 400

    # Manually set status to GENERATED via update
    client.put(
        f"{DOCUMENTS_PREFIX}/{doc_id}",
        json={"status": "generated"},
        headers=_doc_headers(admin_jwt),
    )

    # Now confirm
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/{doc_id}/confirm",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "confirmed"


def test_confirm_document_not_found(client, admin_jwt):
    """Confirm non-existent document returns 404."""
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/99999/confirm",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 404


def test_archive_document(client, admin_jwt):
    """Archive a document."""
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "commercial_invoice", "title": "Archive Me"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    resp = client.post(
        f"{DOCUMENTS_PREFIX}/{doc_id}/archive",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "archived"
    assert data["archived_at"] is not None


def test_archive_document_not_found(client, admin_jwt):
    """Archive non-existent document returns 404."""
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/99999/archive",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 404


def test_document_pagination(client, admin_jwt):
    """Pagination works correctly."""
    # Create several docs
    for i in range(5):
        client.post(
            f"{DOCUMENTS_PREFIX}/",
            json={"doc_type": "other", "title": f"Paginated {i}"},
            headers=_doc_headers(admin_jwt),
        )

    # Limit to 2
    resp = client.get(
        f"{DOCUMENTS_PREFIX}/?limit=2",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) <= 2

    # Skip first 2
    resp = client.get(
        f"{DOCUMENTS_PREFIX}/?skip=2&limit=5",
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) <= 5


def test_viewer_can_list_documents(client, viewer_jwt):
    """Viewer role can list documents (has documents:read permission)."""
    resp = client.get(f"{DOCUMENTS_PREFIX}/", headers=_doc_headers(viewer_jwt))
    assert resp.status_code == 200


def test_viewer_cannot_create_document(client, viewer_jwt):
    """Viewer role cannot create documents."""
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "other", "title": "Nope"},
        headers=_doc_headers(viewer_jwt),
    )
    assert resp.status_code == 403


def test_unauthenticated_access_denied(client):
    """Unauthenticated requests are denied."""
    resp = client.get(f"{DOCUMENTS_PREFIX}/")
    assert resp.status_code in (401, 403)


def test_download_pdf_not_generated(client, admin_jwt):
    """Download PDF for document without pdf_path returns 404."""
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={"doc_type": "other", "title": "No PDF"},
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    resp = client.get(f"{DOCUMENTS_PREFIX}/download/{doc_id}", headers=_doc_headers(admin_jwt))
    assert resp.status_code == 404


def test_create_all_document_types(client, admin_jwt):
    """Create each document type and verify correct doc_no prefix."""
    type_prefix_map = {
        "bill_of_lading": "BL",
        "customs_declaration": "CD",
        "commercial_invoice": "CI",
        "packing_list": "PL",
        "certificate_of_origin": "CO",
        "insurance_certificate": "IC",
        "mate_receipt": "MR",
        "delivery_order": "DO",
    }
    for doc_type, expected_prefix in type_prefix_map.items():
        resp = client.post(
            f"{DOCUMENTS_PREFIX}/",
            json={"doc_type": doc_type, "title": f"Type: {doc_type}"},
            headers=_doc_headers(admin_jwt),
        )
        assert resp.status_code == 201, f"Failed to create {doc_type}"
        data = resp.json()
        assert data["doc_no"].startswith(expected_prefix), \
            f"Expected prefix {expected_prefix}, got {data['doc_no']}"


def test_generate_and_save_document(client, admin_jwt):
    """Generate PDF and save to document record."""
    # Create a B/L document first
    create_resp = client.post(
        f"{DOCUMENTS_PREFIX}/",
        json={
            "doc_type": "bill_of_lading",
            "title": "Generate & Save Test",
            "shipper_name": "Test Shipper",
            "consignee_name": "Test Consignee",
        },
        headers=_doc_headers(admin_jwt),
    )
    assert create_resp.status_code == 201
    doc_id = create_resp.json()["id"]

    # Generate PDF and save — doc_id is a query param, body is GeneratePDFRequest
    payload = {
        "doc_type": "bill_of_lading",
        "language": "en",
        "data": {
            "bl_no": "BL-TEST-001",
            "shipper": "Test Shipper Co.",
            "consignee": "Test Consignee Ltd.",
            "notify_party": "Notify Party Inc.",
            "vessel": "Test Vessel",
            "voyage": "001E",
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
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/generate-and-save?doc_id={doc_id}",
        json=payload,
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == doc_id
    assert data["status"] == "generated"
    assert data["pdf_path"] is not None
    assert data["pdf_generated_at"] is not None


def test_generate_and_save_not_found(client, admin_jwt):
    """Generate-and-save for non-existent document returns 404."""
    payload = {
        "doc_type": "bill_of_lading",
        "language": "en",
        "data": {"bl_no": "X"},
    }
    resp = client.post(
        f"{DOCUMENTS_PREFIX}/generate-and-save?doc_id=99999",
        json=payload,
        headers=_doc_headers(admin_jwt),
    )
    assert resp.status_code == 404
