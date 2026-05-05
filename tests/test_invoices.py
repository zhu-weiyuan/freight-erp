"""发票 API 测试。"""


def test_create_invoice(client, admin_jwt):
    resp = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable",
            "customer_id": None,
            "currency": "USD",
            "tax_rate": 0.13,
            "lines": [
                {"description": "海运费", "quantity": 1, "unit_price": 5000},
            ],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["invoice_no"].startswith("AR")
    assert data["subtotal"] == 5000


def test_list_invoices(client, admin_jwt):
    resp = client.get("/api/v1/invoices/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    assert "total" in resp.json()


def test_get_invoice(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    resp = client.get(f"/api/v1/invoices/{invoice_id}", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200


def test_get_invoice_not_found(client, admin_jwt):
    resp = client.get("/api/v1/invoices/99999", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 404


def test_update_invoice(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    resp = client.put(
        f"/api/v1/invoices/{invoice_id}",
        json={"notes": "updated"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200


def test_issue_invoice(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    resp = client.post(
        f"/api/v1/invoices/{invoice_id}/issue",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "issued"


def test_issue_invoice_not_draft(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    client.post(f"/api/v1/invoices/{invoice_id}/issue", headers={"Authorization": f"Bearer {admin_jwt}"})
    resp = client.post(
        f"/api/v1/invoices/{invoice_id}/issue",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 400


def test_record_payment(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    resp = client.post(
        f"/api/v1/invoices/{invoice_id}/payment",
        json={"amount": 50, "payment_date": "2026-05-05"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["paid_amount"] == 50
    assert data["status"] == "partially_paid"


def test_record_full_payment(client, admin_jwt):
    cr = client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "receivable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    invoice_id = cr.json()["id"]
    resp = client.post(
        f"/api/v1/invoices/{invoice_id}/payment",
        json={"amount": 100, "payment_date": "2026-05-05"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "paid"


def test_filter_invoices_by_type(client, admin_jwt):
    client.post(
        "/api/v1/invoices/",
        json={
            "invoice_type": "payable", "customer_id": None,
            "currency": "USD", "tax_rate": 0,
            "lines": [{"description": "test", "quantity": 1, "unit_price": 100}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    resp = client.get(
        "/api/v1/invoices/?invoice_type=payable",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["invoice_no"].startswith("AP")
