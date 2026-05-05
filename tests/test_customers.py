"""客户 API 测试。"""


def test_create_customer(client, admin_jwt):
    resp = client.post(
        "/api/v1/customers/",
        json={
            "name": "Test Corp",
            "customer_type": "shipper",
            "country": "China",
            "city": "Shanghai",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Test Corp"


def test_list_customers(client, admin_jwt):
    resp = client.get("/api/v1/customers/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    assert "total" in resp.json()


def test_get_customer(client, admin_jwt):
    cr = client.post(
        "/api/v1/customers/",
        json={
            "name": "Test Corp 2",
            "customer_type": "consignee",
            "country": "China",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    customer_id = cr.json()["id"]
    resp = client.get(f"/api/v1/customers/{customer_id}", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200


def test_get_customer_not_found(client, admin_jwt):
    resp = client.get("/api/v1/customers/99999", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 404


def test_update_customer(client, admin_jwt):
    cr = client.post(
        "/api/v1/customers/",
        json={
            "name": "Test Corp 3",
            "customer_type": "both",
            "country": "China",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    customer_id = cr.json()["id"]
    resp = client.put(
        f"/api/v1/customers/{customer_id}",
        json={"name": "Updated Corp"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Corp"


def test_delete_customer(client, admin_jwt):
    cr = client.post(
        "/api/v1/customers/",
        json={
            "name": "Test Corp 4",
            "customer_type": "shipper",
            "country": "China",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    customer_id = cr.json()["id"]
    resp = client.delete(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200


def test_search_customers(client, admin_jwt):
    client.post(
        "/api/v1/customers/",
        json={
            "name": "Searchable Corp",
            "customer_type": "shipper",
            "country": "China",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    resp = client.get(
        "/api/v1/customers/?keyword=Searchable",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1
