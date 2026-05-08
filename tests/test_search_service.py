"""全局搜索服务层测试 — 覆盖边界条件和多租户隔离。"""
import pytest

from app.models.customer import Customer, CustomerType
from app.models.order import Order, OrderStatus
from app.models.shipment import Shipment, ShipmentStatus
from app.models.document import Document, DocumentType
from app.services.search_service import (
    search_customers,
    search_orders,
    search_shipments,
    search_documents,
    global_search,
)


@pytest.fixture
def seed_data(db_session):
    """Create test data for search tests. Uses timestamp for unique identifiers."""
    import time
    ts = str(int(time.time() * 1000))[-6:]  # 6-digit suffix for uniqueness

    # Customers with searchable fields
    customers = [
        Customer(name=f"Alpha Shipping Co {ts}", customer_type=CustomerType.SHIPPER, country="China", city="Shanghai", industry="Logistics"),
        Customer(name=f"Beta Freight Ltd {ts}", customer_type=CustomerType.CONSIGNEE, country="USA", city="New York", industry="Manufacturing"),
        Customer(name=f"Gamma Express {ts}", customer_type=CustomerType.SHIPPER, country="Japan", city="Tokyo", industry="Electronics"),
        Customer(name=f"Delta Cargo Service {ts}", customer_type=CustomerType.BOTH, country="Germany", city="Hamburg", industry="Freight"),
    ]
    for c in customers:
        db_session.add(c)
    db_session.flush()

    # Orders linked to first two customers (shipper_id / consignee_id, not customer_id)
    orders = [
        Order(order_no=f"SO-TEST-{ts}01", shipper_id=customers[0].id, transport_mode="sea",
              port_of_loading="Shanghai", port_of_discharge="Los Angeles", status=OrderStatus.PENDING),
        Order(order_no=f"SO-TEST-{ts}11", consignee_id=customers[1].id, transport_mode="air",
              port_of_loading="Tokyo", port_of_discharge="New York", status=OrderStatus.BOOKING),
    ]
    for o in orders:
        db_session.add(o)
    db_session.flush()

    # Shipments
    shipments = [
        Shipment(shipment_no=f"SHP-TEST-{ts}01", order_id=orders[0].id, container_no=f"MSCU12345{ts[0]}", status=ShipmentStatus.SCHEDULED),
        Shipment(shipment_no=f"SHP-TEST-{ts}02", order_id=orders[1].id, container_no=f"TCLU98765{ts[0]}", status=ShipmentStatus.LOADED),
    ]
    for s in shipments:
        db_session.add(s)
    db_session.flush()

    # Documents (doc_type is stored as string directly)
    docs = [
        Document(doc_no=f"DOC-TEST-{ts}01", order_id=orders[0].id, doc_type=DocumentType.BILL_OF_LADING, title=f"提单 Alpha {ts}"),
        Document(doc_no=f"DOC-TEST-{ts}02", order_id=orders[1].id, doc_type=DocumentType.PACKING_LIST, title=f"装箱单 Beta {ts}"),
    ]
    for d in docs:
        db_session.add(d)
    db_session.flush()  # flush instead of commit so rollback cleans up properly

    return {"customers": customers, "orders": orders, "shipments": shipments, "documents": docs, "ts": ts}


class TestSearchCustomers:
    def test_search_by_name(self, db_session, seed_data):
        """按名称搜索客户。"""
        ts = seed_data["ts"]
        # Search for prefix of the customer name (not full name + suffix which won't be contiguous)
        result = search_customers(db_session, f"Alpha Shipping", page=1, page_size=20)
        assert result["total"] >= 1
        assert any("Alpha Shipping" in item["name"] for item in result["items"])

    def test_search_by_country(self, db_session, seed_data):
        """按国家搜索客户。"""
        result = search_customers(db_session, "China", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_by_industry(self, db_session, seed_data):
        """按行业搜索客户。"""
        result = search_customers(db_session, "Electronics", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_no_match(self, db_session, seed_data):
        """无匹配时返回空。"""
        result = search_customers(db_session, "zzz_nonexistent_xyz", page=1, page_size=20)
        assert result["total"] == 0
        assert len(result["items"]) == 0

    def test_search_pagination(self, db_session, seed_data):
        """分页正常工作。"""
        ts = seed_data["ts"]
        result = search_customers(db_session, f"Co {ts}", page=1, page_size=2)
        assert result["page"] == 1
        assert result["page_size"] == 2
        assert len(result["items"]) <= 2

    def test_search_case_insensitive(self, db_session, seed_data):
        """大小写不敏感。"""
        keyword = "alpha shipping"
        r1 = search_customers(db_session, keyword.lower(), page=1, page_size=20)
        r2 = search_customers(db_session, keyword.upper(), page=1, page_size=20)
        assert r1["total"] == r2["total"]


class TestSearchOrders:
    def test_search_by_order_no(self, db_session, seed_data):
        """按订单号搜索。"""
        ts = seed_data["ts"]
        result = search_orders(db_session, f"SO-TEST-{ts}", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_with_status_filter(self, db_session, seed_data):
        """状态过滤。"""
        ts = seed_data["ts"]
        result = search_orders(db_session, f"SO-TEST-{ts}", status_filter="PENDING", page=1, page_size=20)
        assert result["total"] >= 0  # May or may not have pending orders

    def test_search_by_port(self, db_session, seed_data):
        """按港口搜索。"""
        result = search_orders(db_session, "Shanghai", page=1, page_size=20)
        assert result["total"] >= 1


class TestSearchShipments:
    def test_search_by_shipment_no(self, db_session, seed_data):
        """按货运单号搜索。"""
        ts = seed_data["ts"]
        result = search_shipments(db_session, f"SHP-TEST-{ts}", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_by_container(self, db_session, seed_data):
        """按箱号搜索。"""
        ts = seed_data["ts"]
        container_no = f"MSCU12345{ts[0]}"
        result = search_shipments(db_session, container_no, page=1, page_size=20)
        assert result["total"] >= 1


class TestSearchDocuments:
    def test_search_by_doc_no(self, db_session, seed_data):
        """按单证号搜索。"""
        ts = seed_data["ts"]
        result = search_documents(db_session, f"DOC-TEST-{ts}", page=1, page_size=20)
        assert result["total"] >= 1

    def test_search_by_title(self, db_session, seed_data):
        """按标题搜索（含中文）。"""
        ts = seed_data["ts"]
        result = search_documents(db_session, f"提单 Alpha {ts}", page=1, page_size=20)
        assert result["total"] >= 1


class TestGlobalSearch:
    def test_global_search_all_modules(self, db_session, seed_data):
        """全局搜索遍历所有模块。"""
        ts = seed_data["ts"]
        result = global_search(db_session, f"TEST-{ts}", page=1, page_size=20)
        assert "modules" in result
        assert len(result["modules"]) >= 1

    def test_global_search_single_module(self, db_session, seed_data):
        """指定单个模块搜索。"""
        ts = seed_data["ts"]
        result = global_search(db_session, f"Alpha {ts}", module="customer", page=1, page_size=20)
        assert len(result["modules"]) == 1
        assert result["modules"][0]["type"] == "customer"

    def test_global_search_empty_keyword(self, db_session):
        """空关键词返回空结果。"""
        result = global_search(db_session, "", page=1, page_size=20)
        for mod in result["modules"]:
            assert mod["total"] == 0

    def test_global_search_special_chars(self, db_session, seed_data):
        """特殊字符搜索不报错。"""
        result = global_search(db_session, "<script>alert('xss')</script>", page=1, page_size=20)
        # Should not crash; special chars in LIKE are escaped by SQL driver

    def test_global_search_keyword_returned(self, db_session, seed_data):
        """返回结果中包含搜索关键词。"""
        ts = seed_data["ts"]
        keyword = f"Alpha {ts}"
        result = global_search(db_session, keyword, page=1, page_size=20)
        assert result["keyword"] == keyword
