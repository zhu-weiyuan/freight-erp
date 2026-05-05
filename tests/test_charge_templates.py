"""费用模板测试。"""


def test_list_templates_empty(client, admin_jwt):
    """初始状态模板列表为空。"""
    resp = client.get(
        "/api/v1/charge-templates/",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["items"] == []


def test_get_categories(client, admin_jwt):
    """获取费用分类选项。"""
    resp = client.get(
        "/api/v1/charge-templates/categories",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    categories = resp.json()
    assert isinstance(categories, list)
    assert len(categories) > 0
    # Check that ocean_freight exists
    cat_values = [c["value"] for c in categories]
    assert "ocean_freight" in cat_values


def test_create_template(client, admin_jwt):
    """创建费用模板。"""
    resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "上海-美西海运费",
            "description": "标准40HQ集装箱海运费",
            "category": "ocean_freight",
            "unit": "per_container",
            "unit_price": 2500.00,
            "currency": "USD",
            "transport_mode": "sea",
            "origin_port": "Shanghai",
            "destination_port": "Los Angeles",
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "上海-美西海运费"
    assert data["category"] == "ocean_freight"
    assert data["unit_price"] == 2500.00
    assert data["is_active"] is True


def test_create_and_list(client, admin_jwt):
    """创建后列表应包含新模板。"""
    # Create
    resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "THC 起运港",
            "category": "thc",
            "unit": "flat",
            "unit_price": 150.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 201

    # List
    resp = client.get(
        "/api/v1/charge-templates/",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    names = [item["name"] for item in data["items"]]
    assert "THC 起运港" in names


def test_get_template(client, admin_jwt):
    """获取单个模板。"""
    # Create first
    create_resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "报关费标准",
            "category": "customs_clearance",
            "unit": "flat",
            "unit_price": 200.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    template_id = create_resp.json()["id"]

    # Get
    resp = client.get(
        f"/api/v1/charge-templates/{template_id}",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "报关费标准"


def test_update_template(client, admin_jwt):
    """更新费用模板。"""
    # Create
    create_resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "旧名称",
            "category": "other",
            "unit": "flat",
            "unit_price": 100.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    template_id = create_resp.json()["id"]

    # Update
    resp = client.put(
        f"/api/v1/charge-templates/{template_id}",
        json={
            "name": "新名称",
            "unit_price": 150.00,
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "新名称"
    assert data["unit_price"] == 150.00


def test_delete_template(client, admin_jwt):
    """删除费用模板（软删除）。"""
    # Create
    create_resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "待删除模板",
            "category": "other",
            "unit": "flat",
            "unit_price": 50.00,
            "invoice_type": "payable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    template_id = create_resp.json()["id"]

    # Delete
    resp = client.delete(
        f"/api/v1/charge-templates/{template_id}",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 204

    # Should not appear in active list
    resp = client.get(
        "/api/v1/charge-templates/",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    ids = [item["id"] for item in resp.json()["items"]]
    assert template_id not in ids


def test_apply_templates(client, admin_jwt):
    """根据模板生成发票行项目。"""
    # Create two templates
    t1_resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "海运费",
            "category": "ocean_freight",
            "unit": "per_container",
            "unit_price": 2000.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    t1_id = t1_resp.json()["id"]

    t2_resp = client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "文件费",
            "category": "documentation",
            "unit": "flat",
            "unit_price": 50.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    t2_id = t2_resp.json()["id"]

    # Apply with quantity=3 (3 containers)
    resp = client.post(
        "/api/v1/charge-templates/apply",
        json={
            "template_ids": [t1_id, t2_id],
            "quantity": 3,
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    lines = data["lines"]
    assert len(lines) == 2

    # Ocean freight: 2000 * 3 = 6000
    ocean_line = next(l for l in lines if "海运费" in l["description"])
    assert ocean_line["amount"] == 6000.00
    assert ocean_line["quantity"] == 3

    # Documentation: flat = 50 (quantity doesn't affect flat)
    doc_line = next(l for l in lines if "文件费" in l["description"])
    assert doc_line["amount"] == 50.00


def test_apply_templates_empty(client, admin_jwt):
    """空模板列表应返回空行。"""
    resp = client.post(
        "/api/v1/charge-templates/apply",
        json={
            "template_ids": [],
            "quantity": 1,
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["lines"] == []


def test_filter_by_category(client, admin_jwt):
    """按分类过滤模板。"""
    # Create a THC template
    client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "THC 目的港",
            "category": "thc",
            "unit": "flat",
            "unit_price": 300.00,
            "invoice_type": "payable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )

    # Filter by category
    resp = client.get(
        "/api/v1/charge-templates/?category=thc",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["category"] == "thc"


def test_filter_by_keyword(client, admin_jwt):
    """按关键词搜索模板。"""
    client.post(
        "/api/v1/charge-templates/",
        json={
            "name": "特殊仓储费",
            "description": "冷藏柜特殊仓储",
            "category": "warehouse",
            "unit": "flat",
            "unit_price": 80.00,
            "invoice_type": "receivable",
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )

    resp = client.get(
        "/api/v1/charge-templates/?keyword=仓储",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


def test_unauthorized(client):
    """未认证访问费用模板应返回 401。"""
    resp = client.get("/api/v1/charge-templates/")
    assert resp.status_code == 401


def test_viewer_can_list(client, viewer_jwt):
    """Viewer 可浏览费用模板。"""
    resp = client.get(
        "/api/v1/charge-templates/",
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert resp.status_code == 200
