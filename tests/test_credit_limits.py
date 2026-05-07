"""信用额度管理模块测试。"""
import pytest
from sqlalchemy.orm import Session


# ─── Service-level tests (direct, no HTTP) ──────────────────────

def test_update_credit_limit_not_found(db_session):
    """update_credit_limit returns None for non-existent id."""
    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    result = service.update_credit_limit(99999, {"credit_limit": 100})
    assert result is None


def test_delete_credit_limit_not_found(db_session):
    """delete_credit_limit returns False for non-existent id."""
    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    result = service.delete_credit_limit(99999)
    assert result is False


def test_update_status_zero_limit_no_usage(db_session, default_tenant):
    """_update_status with credit_limit=0 and current_usage=0 → NORMAL."""
    from app.models.credit_limit import CreditLimit, CreditStatus
    limit = CreditLimit(
        customer_id=1,
        credit_limit=0,
        current_usage=0,
        tenant_id=default_tenant.id,
    )
    db_session.add(limit)
    db_session.commit()

    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    service._update_status(limit)
    assert limit.status == CreditStatus.NORMAL


def test_update_status_zero_limit_with_usage(db_session, default_tenant):
    """_update_status with credit_limit=0 and current_usage>0 → EXCEEDED."""
    from app.models.credit_limit import CreditLimit, CreditStatus
    limit = CreditLimit(
        customer_id=2,
        credit_limit=0,
        current_usage=100.0,
        tenant_id=default_tenant.id,
    )
    db_session.add(limit)
    db_session.commit()

    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    service._update_status(limit)
    assert limit.status == CreditStatus.EXCEEDED


def test_check_credit_no_limit_set(db_session):
    """check_credit with no credit limit → can_place_order=True."""
    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    result = service.check_credit(customer_id=99999, order_amount=500)
    assert result["can_place_order"] is True
    assert result["status"] == "no_limit_set"


def test_record_transaction_and_list(db_session, default_tenant):
    """record_transaction creates a CreditTransaction and list_transactions returns it."""
    # Use unique customer_id to avoid collision with API-level tests
    CUSTOMER_ID = 9001
    """record_transaction creates a CreditTransaction and list_transactions returns it."""
    from app.models.credit_limit import CreditLimit
    from app.services.credit_limit_service import CreditLimitService

    limit = CreditLimit(
        customer_id=CUSTOMER_ID,
        credit_limit=10000.0,
        current_usage=5000.0,
        tenant_id=default_tenant.id,
    )
    db_session.add(limit)
    db_session.commit()

    service = CreditLimitService(db_session)

    # Record a transaction
    txn = service.record_transaction(
        customer_id=CUSTOMER_ID,
        transaction_type="order_placed",
        amount_change=2000.0,
        reference_no="ORD-001",
        description="New order placed",
        currency="USD",
    )
    assert txn.amount_change == 2000.0
    assert txn.balance_after == 7000.0

    # List transactions
    result = service.list_transactions(customer_id=CUSTOMER_ID)
    assert result["total"] >= 1
    assert len(result["items"]) >= 1


def test_record_transaction_no_limit(db_session):
    """record_transaction raises ValueError when no credit limit set."""
    from app.services.credit_limit_service import CreditLimitService
    service = CreditLimitService(db_session)
    with pytest.raises(ValueError, match="No credit limit"):
        service.record_transaction(
            customer_id=99999,
            transaction_type="order_placed",
            amount_change=100.0,
        )


def test_refresh_all(db_session, default_tenant):
    """refresh_all recalculates usage for all credit limits."""
    from app.models.credit_limit import CreditLimit
    from app.services.credit_limit_service import CreditLimitService

    for i in range(3):
        limit = CreditLimit(
            customer_id=100 + i,
            credit_limit=5000.0,
            current_usage=0,
            tenant_id=default_tenant.id,
        )
        db_session.add(limit)
    db_session.commit()

    service = CreditLimitService(db_session)
    count = service.refresh_all()
    assert count == 3


# ─── 辅助函数 ──────────────────────────────────────

def _auth_header(admin_jwt: str) -> dict:
    return {"Authorization": f"Bearer {admin_jwt}"}


def _create_customer(client, admin_jwt: str, name: str) -> int:
    """通过 API 创建客户，返回 customer_id。"""
    resp = client.post(
        "/api/v1/customers/",
        json={"name": name, "customer_type": "shipper", "country": "China"},
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200, f"Create customer failed: {resp.text}"
    return resp.json()["id"]


# ─── 信用额度 CRUD 测试 ──────────────────────────────────────

def test_create_credit_limit(client, admin_jwt: str):
    """创建客户信用额度。"""
    customer_id = _create_customer(client, admin_jwt, "Test Corp")

    resp = client.post(
        "/api/v1/credit-limits/",
        json={
            "customer_id": customer_id,
            "credit_limit": 50000.0,
            "currency": "USD",
            "warning_threshold": 0.8,
            "is_enforced": True,
        },
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["customer_id"] == customer_id
    assert data["credit_limit"] == 50000.0
    assert data["available"] == 50000.0


def test_get_credit_limit(client, admin_jwt: str):
    """获取信用额度详情。"""
    customer_id = _create_customer(client, admin_jwt, "Get Corp")

    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 30000.0},
        headers=_auth_header(admin_jwt),
    )
    limit_id = create_resp.json()["id"]

    resp = client.get(
        f"/api/v1/credit-limits/{limit_id}",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    assert resp.json()["credit_limit"] == 30000.0


def test_update_credit_limit(client, admin_jwt: str):
    """更新信用额度。"""
    customer_id = _create_customer(client, admin_jwt, "Update Corp")

    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 30000.0},
        headers=_auth_header(admin_jwt),
    )
    limit_id = create_resp.json()["id"]

    resp = client.put(
        f"/api/v1/credit-limits/{limit_id}",
        json={"credit_limit": 60000.0, "warning_threshold": 0.9},
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["credit_limit"] == 60000.0
    assert data["warning_threshold"] == 0.9


def test_delete_credit_limit(client, admin_jwt: str):
    """删除信用额度。"""
    customer_id = _create_customer(client, admin_jwt, "Delete Corp")

    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 20000.0},
        headers=_auth_header(admin_jwt),
    )
    limit_id = create_resp.json()["id"]

    resp = client.delete(
        f"/api/v1/credit-limits/{limit_id}",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 204


def test_get_nonexistent_credit_limit(client, admin_jwt: str):
    """获取不存在的信用额度返回 404。"""
    resp = client.get(
        "/api/v1/credit-limits/99999",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 404


# ─── 信用检查测试 ──────────────────────────────────────

def test_check_credit_no_limit(client, admin_jwt: str):
    """未设置信用额度时允许下单。"""
    customer_id = _create_customer(client, admin_jwt, "No Limit Corp")

    resp = client.post(
        f"/api/v1/credit-limits/check?customer_id={customer_id}&order_amount=5000",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["can_place_order"] is True
    assert data["status"] == "no_limit_set"


def test_check_credit_within_limit(client, admin_jwt: str):
    """在额度内允许下单。"""
    customer_id = _create_customer(client, admin_jwt, "Within Corp")

    # 设置信用额度
    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 50000.0},
        headers=_auth_header(admin_jwt),
    )
    assert create_resp.status_code == 201

    resp = client.post(
        f"/api/v1/credit-limits/check?customer_id={customer_id}&order_amount=10000",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["can_place_order"] is True
    assert data["available"] == pytest.approx(50000.0)


def test_check_credit_exceeds_limit(client, admin_jwt: str):
    """超过额度时禁止下单（强制检查开启）。"""
    customer_id = _create_customer(client, admin_jwt, "Exceed Corp")

    # 设置小额度
    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 5000.0, "is_enforced": True},
        headers=_auth_header(admin_jwt),
    )
    assert create_resp.status_code == 201

    resp = client.post(
        f"/api/v1/credit-limits/check?customer_id={customer_id}&order_amount=10000",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["can_place_order"] is False
    assert "超出" in data["warning_message"]


def test_check_credit_warning_threshold(client, admin_jwt: str):
    """接近额度上限时发出警告但允许下单。"""
    customer_id = _create_customer(client, admin_jwt, "Warning Corp")

    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 10000.0, "warning_threshold": 0.8},
        headers=_auth_header(admin_jwt),
    )
    assert create_resp.status_code == 201

    # 订单金额 9000，使用率将达 90% > 80% 阈值
    resp = client.post(
        f"/api/v1/credit-limits/check?customer_id={customer_id}&order_amount=9000",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["can_place_order"] is True
    assert data["warning_message"] is not None
    assert "接近" in data["warning_message"]


# ─── 信用交易记录测试 ──────────────────────────────────────

def test_list_transactions_empty(client, admin_jwt: str):
    """无交易记录时返回空列表。"""
    customer_id = _create_customer(client, admin_jwt, "Empty Txn Corp")

    resp = client.get(
        f"/api/v1/credit-limits/transactions/{customer_id}",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["items"] == []


# ─── 权限测试 ──────────────────────────────────────

def test_credit_limit_requires_auth(client):
    """未认证请求被拒绝。"""
    resp = client.get("/api/v1/credit-limits/1")
    assert resp.status_code in (401, 403)


# ─── 刷新所有额度测试 ──────────────────────────────────────

def test_refresh_all(client, admin_jwt: str):
    """刷新所有客户信用额度。"""
    customer_id = _create_customer(client, admin_jwt, "Refresh Corp")

    create_resp = client.post(
        "/api/v1/credit-limits/",
        json={"customer_id": customer_id, "credit_limit": 25000.0},
        headers=_auth_header(admin_jwt),
    )
    assert create_resp.status_code == 201

    resp = client.post(
        "/api/v1/credit-limits/refresh-all",
        headers=_auth_header(admin_jwt),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "Refreshed" in data["message"]
