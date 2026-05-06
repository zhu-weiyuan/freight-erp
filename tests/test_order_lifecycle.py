"""订单完整生命周期测试 — 从创建到完成/取消。"""
import pytest

from app.models.order import Order, OrderStatus
from app.services.order_service import OrderService


# ─── Service 层状态机测试 ──────────────────────

def _create_order(db_session, order_no: str, status: OrderStatus) -> Order:
    order = Order(
        order_no=order_no,
        status=status,
        currency="USD",
        total_freight=1000.0,
        transport_mode="SEA",
    )
    db_session.add(order)
    db_session.commit()
    db_session.refresh(order)
    return order


def test_order_forward_lifecycle(db_session):
    """正向流程: pending → booking → booked → ... → completed"""
    order = _create_order(db_session, "FF001", OrderStatus.PENDING)
    svc = OrderService(db_session)

    transitions = [
        OrderStatus.BOOKING,
        OrderStatus.BOOKED,
        OrderStatus.PICKUP_SCHEDULED,
        OrderStatus.CUSTOMS_DECLARED,
        OrderStatus.LOADED,
        OrderStatus.IN_TRANSIT,
        OrderStatus.ARRIVED,
        OrderStatus.CUSTOMS_CLEARED,
        OrderStatus.DELIVERING,
        OrderStatus.COMPLETED,
    ]

    for target in transitions:
        svc.transition_status(order.id, target)
        db_session.refresh(order)
        assert order.status == target


def test_order_cancel_from_pending(db_session):
    """从 pending 状态可以取消。"""
    order = _create_order(db_session, "FF002", OrderStatus.PENDING)
    svc = OrderService(db_session)
    svc.transition_status(order.id, OrderStatus.CANCELLED)
    db_session.refresh(order)
    assert order.status == OrderStatus.CANCELLED


def test_order_cancel_from_booking(db_session):
    """从 booking 状态可以取消。"""
    order = _create_order(db_session, "FF003", OrderStatus.BOOKING)
    svc = OrderService(db_session)
    svc.transition_status(order.id, OrderStatus.CANCELLED)
    db_session.refresh(order)
    assert order.status == OrderStatus.CANCELLED


def test_order_invalid_transition(db_session):
    """不允许的跳转应抛出 ValueError。"""
    order = _create_order(db_session, "FF004", OrderStatus.PENDING)
    svc = OrderService(db_session)
    with pytest.raises(ValueError, match="不允许"):
        svc.transition_status(order.id, OrderStatus.COMPLETED)


def test_order_cannot_transition_from_completed(db_session):
    """completed 状态不能再流转。"""
    order = _create_order(db_session, "FF005", OrderStatus.COMPLETED)
    svc = OrderService(db_session)
    with pytest.raises(ValueError):
        svc.transition_status(order.id, OrderStatus.DELIVERING)


def test_order_cannot_transition_from_cancelled(db_session):
    """cancelled 状态不能再流转。"""
    order = _create_order(db_session, "FF006", OrderStatus.CANCELLED)
    svc = OrderService(db_session)
    with pytest.raises(ValueError):
        svc.transition_status(order.id, OrderStatus.PENDING)


def test_order_not_found_transition(db_session):
    """不存在的订单应抛出 ValueError。"""
    svc = OrderService(db_session)
    with pytest.raises(ValueError, match="不存在"):
        svc.transition_status(99999, OrderStatus.BOOKING)


# ─── API 层集成测试 ──────────────────────

def test_order_create_via_api(client, admin_jwt):
    """通过 API 创建订单。"""
    resp = client.post(
        "/api/v1/orders/",
        json={
            "transport_mode": "sea",
            "trade_term": "FOB",
            "currency": "USD",
            "container_type": "20GP",
            "container_count": 1,
            "items": [
                {"description": "电子产品", "quantity": 100, "weight_per_unit": 0.5},
            ],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "pending"
    assert "order_no" in data
    assert data["order_no"].startswith("FF")


def test_order_status_transition_via_api(client, admin_jwt):
    """通过 API 进行状态流转。"""
    resp = client.post(
        "/api/v1/orders/",
        json={
            "transport_mode": "sea",
            "currency": "USD",
            "items": [{"description": "测试商品", "quantity": 10, "weight_per_unit": 2.0}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    order_id = resp.json()["id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "booking"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "booking"


def test_order_invalid_transition_via_api(client, admin_jwt):
    """通过 API 进行非法状态流转应返回 400。"""
    resp = client.post(
        "/api/v1/orders/",
        json={
            "transport_mode": "sea",
            "currency": "USD",
            "items": [{"description": "测试商品", "quantity": 5, "weight_per_unit": 2.0}],
        },
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    order_id = resp.json()["id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "completed"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 400, resp.text
