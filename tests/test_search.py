"""全局搜索功能测试。"""
import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

from app.models.customer import Customer
from app.models.order import Order, OrderStatus, TransportMode
from app.models.shipment import Shipment, ShipmentStatus
from app.models.document import Document, DocumentType, DocumentStatus


@pytest.fixture
def search_customer(db, tenant):
    c = Customer(
        name="测试搜索客户ABC",
        city="上海",
        country="中国",
        tenant_id=tenant.id,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@pytest.fixture
def search_order(db, tenant, search_customer):
    o = Order(
        order_no="SO-TEST-001",
        booking_no="BK-SEARCH-999",
        bl_no="BL-SEARCH-888",
        shipper_id=search_customer.id,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        status=OrderStatus.PENDING,
        etd=datetime.utcnow() + timedelta(days=5),
        tenant_id=tenant.id,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return o


@pytest.fixture
def search_shipment(db, tenant, search_order):
    s = Shipment(
        shipment_no="SH-SEARCH-001",
        container_no="TESTU1234567",
        seal_no="SEAL-SEARCH-999",
        order_id=search_order.id,
        status=ShipmentStatus.SCHEDULED,
        tenant_id=tenant.id,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@pytest.fixture
def search_document(db, tenant, search_order):
    d = Document(
        doc_no="DOC-SEARCH-001",
        reference_no="REF-SEARCH-777",
        title="搜索测试提单",
        doc_type=DocumentType.BILL_OF_LADING,
        status=DocumentStatus.DRAFT,
        shipper_name="测试发货人",
        consignee_name="测试收货人",
        order_id=search_order.id,
        tenant_id=tenant.id,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


# ─── Service layer tests ──────────────────────────────────────

class TestSearchService:
    def test_search_customers_by_name(self, db, search_customer):
        from app.services.search_service import search_customers
        result = search_customers(db, "ABC", page=1, page_size=20)
        assert result["total"] >= 1
        assert any(item["name"] == "测试搜索客户ABC" for item in result["items"])

    def test_search_customers_no_match(self, db):
        from app.services.search_service import search_customers
        result = search_customers(db, "zzz_not_exist_xxx", page=1, page_size=20)
        assert result["total"] == 0
        assert len(result["items"]) == 0

    def test_search_orders_by_order_no(self, db, search_order):
        from app.services.search_service import search_orders
        result = search_orders(db, "SO-TEST-001", page=1, page_size=20)
        assert result["total"] >= 1
        assert any(item["order_no"] == "SO-TEST-001" for item in result["items"])

    def test_search_orders_by_bl_no(self, db, search_order):
        from app.services.search_service import search_orders
        result = search_orders(db, "BL-SEARCH-888", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_orders_status_filter(self, db, search_order):
        from app.services.search_service import search_orders
        result = search_orders(db, "SO-TEST-001", status_filter="pending", page=1, page_size=20)
        assert result["total"] >= 1
        result_cancelled = search_orders(db, "SO-TEST-001", status_filter="cancelled", page=1, page_size=20)
        assert result_cancelled["total"] == 0

    def test_search_shipments_by_container(self, db, search_shipment):
        from app.services.search_service import search_shipments
        result = search_shipments(db, "TESTU1234567", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_shipments_by_seal(self, db, search_shipment):
        from app.services.search_service import search_shipments
        result = search_shipments(db, "SEAL-SEARCH-999", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_documents_by_doc_no(self, db, search_document):
        from app.services.search_service import search_documents
        result = search_documents(db, "DOC-SEARCH-001", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_documents_by_shipper(self, db, search_document):
        from app.services.search_service import search_documents
        result = search_documents(db, "测试发货人", page=1, page_size=20)
        assert result["total"] >= 1

    def test_global_search_all_modules(self, db, search_customer, search_order, search_shipment, search_document):
        from app.services.search_service import global_search
        result = global_search(db, "SEARCH", page=1, page_size=20)
        assert len(result["modules"]) == 4  # customer, order, shipment, document
        assert result["total"] >= 4

    def test_global_search_single_module(self, db, search_customer):
        from app.services.search_service import global_search
        result = global_search(db, "ABC", module="customer", page=1, page_size=20)
        assert len(result["modules"]) == 1
        assert result["modules"][0]["type"] == "customer"

    def test_global_search_empty_keyword(self, db):
        from app.services.search_service import global_search
        result = global_search(db, "", page=1, page_size=20)
        assert result["total"] == 0
        assert len(result["modules"]) == 0

    def test_global_search_whitespace_keyword(self, db):
        from app.services.search_service import global_search
        result = global_search(db, "   ", page=1, page_size=20)
        assert result["total"] == 0


# ─── API endpoint tests ──────────────────────────────────────

class TestSearchAPI:
    def test_global_search_endpoint(self, client, auth_headers, search_customer):
        resp = client.get("/api/v1/search?q=ABC", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "modules" in data
        assert data["keyword"] == "ABC"

    def test_search_customers_endpoint(self, client, auth_headers, search_customer):
        resp = client.get("/api/v1/search/customers?q=ABC", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "customer"
        assert data["total"] >= 1

    def test_search_orders_endpoint(self, client, auth_headers, search_order):
        resp = client.get("/api/v1/search/orders?q=SO-TEST-001", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "order"

    def test_search_orders_with_status(self, client, auth_headers, search_order):
        resp = client.get("/api/v1/search/orders?q=SO-TEST-001&status=pending", headers=auth_headers)
        assert resp.status_code == 200

    def test_search_shipments_endpoint(self, client, auth_headers, search_shipment):
        resp = client.get("/api/v1/search/shipments?q=TESTU1234567", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "shipment"

    def test_search_documents_endpoint(self, client, auth_headers, search_document):
        resp = client.get("/api/v1/search/documents?q=DOC-SEARCH-001", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "document"

    def test_search_requires_auth(self, client):
        resp = client.get("/api/v1/search?q=test")
        assert resp.status_code in (401, 403)

    def test_search_pagination(self, client, auth_headers, search_customer):
        resp = client.get("/api/v1/search/customers?q=ABC&page=1&page_size=5", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 1
        assert data["page_size"] == 5

    def test_search_module_param(self, client, auth_headers, search_customer):
        resp = client.get("/api/v1/search?q=ABC&module=customer", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["modules"]) == 1
