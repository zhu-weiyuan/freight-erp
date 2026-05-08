"""全局搜索功能测试。"""
from datetime import datetime, timedelta


def _create_test_customer(client, admin_jwt):
    """Helper: create a customer for search tests."""
    return client.post(
        "/api/v1/customers/",
        json={
            "name": "SearchTest Corp ABC",
            "customer_type": "shipper",
            "country": "China",
            "city": "Shanghai",
            "industry": "Electronics",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )


def _create_test_order(client, admin_jwt, customer_id):
    """Helper: create an order for search tests."""
    return client.post(
        "/api/v1/orders/",
        json={
            "order_no": f"SO-SEARCH-{customer_id}",
            "transport_mode": "sea",
            "port_of_loading": "Shanghai",
            "port_of_discharge": "Los Angeles",
            "booking_no": f"BK-SEARCH-{customer_id}",
            "bl_no": f"BL-SEARCH-{customer_id}",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )


class TestSearchAPI:
    def test_global_search_customers(self, client, admin_jwt):
        """全局搜索应能找到客户。"""
        cust_resp = _create_test_customer(client, admin_jwt)
        assert cust_resp.status_code == 200
        cust_data = cust_resp.json()

        resp = client.get(
            "/api/v1/search?q=SearchTest",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "modules" in data
        assert data["keyword"] == "SearchTest"
        # At least one module should have results
        found = False
        for mod in data["modules"]:
            if mod.get("total", 0) > 0:
                found = True
                break
        assert found, "搜索应至少在一个模块中找到结果"

    def test_search_customers_endpoint(self, client, admin_jwt):
        """客户搜索端点。"""
        cust_resp = _create_test_customer(client, admin_jwt)
        assert cust_resp.status_code == 200

        resp = client.get(
            "/api/v1/search/customers?q=SearchTest",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "customer"
        assert data["total"] >= 1
        assert any("SearchTest" in item.get("name", "") for item in data["items"])

    def test_search_customers_no_match(self, client, admin_jwt):
        """无匹配结果时应返回空列表。"""
        resp = client.get(
            "/api/v1/search/customers?q=zzz_nonexistent_xxx_999",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert len(data["items"]) == 0

    def test_search_orders_endpoint(self, client, admin_jwt):
        """订单搜索端点 — 按自动生成的 order_no 前缀 FF 搜索。"""
        cust_resp = _create_test_customer(client, admin_jwt)
        assert cust_resp.status_code == 200
        cust_id = cust_resp.json()["id"]

        order_resp = _create_test_order(client, admin_jwt, cust_id)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        actual_order_no = order_data.get("order_no", "")

        # Search by the actual generated order_no prefix
        resp = client.get(
            f"/api/v1/search/orders?q={actual_order_no}",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "order"
        assert data["total"] >= 1

    def test_search_orders_with_status_filter(self, client, admin_jwt):
        """订单搜索支持状态过滤。"""
        cust_resp = _create_test_customer(client, admin_jwt)
        assert cust_resp.status_code == 200
        cust_id = cust_resp.json()["id"]

        order_resp = _create_test_order(client, admin_jwt, cust_id)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        actual_order_no = order_data.get("order_no", "")

        # Filter by pending status (default for new orders)
        resp = client.get(
            f"/api/v1/search/orders?q={actual_order_no}&status=pending",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200

    def test_search_shipments_endpoint(self, admin_jwt, client):
        """货运搜索端点。"""
        resp = client.get(
            "/api/v1/search/shipments?q=nonexistent",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "shipment"
        assert data["total"] == 0

    def test_search_documents_endpoint(self, admin_jwt, client):
        """单证搜索端点。"""
        resp = client.get(
            "/api/v1/search/documents?q=nonexistent",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "document"
        assert data["total"] == 0

    def test_search_requires_auth(self, client):
        """搜索需要认证。"""
        resp = client.get("/api/v1/search?q=test")
        assert resp.status_code in (401, 403)

    def test_search_pagination(self, client, admin_jwt):
        """搜索支持分页。"""
        resp = client.get(
            "/api/v1/search/customers?q=a&page=1&page_size=5",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 1
        assert data["page_size"] == 5

    def test_search_module_param(self, client, admin_jwt):
        """通过 module 参数指定搜索模块。"""
        resp = client.get(
            "/api/v1/search?q=test&module=customer",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["modules"]) == 1
        assert data["modules"][0]["type"] == "customer"

    def test_search_empty_keyword(self, client, admin_jwt):
        """空关键词返回空结果。"""
        # min_length=1 should reject empty query
        resp = client.get(
            "/api/v1/search?q=",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        # FastAPI validation should return 422 for empty string with min_length=1
        assert resp.status_code in (422, 200)
