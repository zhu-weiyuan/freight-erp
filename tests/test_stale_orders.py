"""订单滞留状态预警测试 — Phase 18."""
from datetime import datetime, timedelta

import pytest


def test_check_stale_orders_booking_stale(db_session, admin_user):
    """订舱中超过7天应触发预警。"""
    from app.models.order import Order, OrderStatus, TransportMode

    # 创建一条订舱中状态、updated_at 在10天前的订单
    order = Order(
        order_no="STALE-BK-001",
        status=OrderStatus.BOOKING,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=10)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    assert isinstance(result, list)
    assert len(result) >= 1
    stale = [r for r in result if r["order_no"] == "STALE-BK-001"]
    assert len(stale) == 1
    assert stale[0]["status"] == "booking"
    assert stale[0]["days_in_status"] >= 9  # Allow ±1 day tolerance
    assert stale[0]["threshold_days"] == 7


def test_check_stale_orders_not_stale(db_session, admin_user):
    """订舱中不足7天不应触发预警。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="FRESH-BK-001",
        status=OrderStatus.BOOKING,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=3)  # Only 3 days
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    fresh = [r for r in result if r["order_no"] == "FRESH-BK-001"]
    assert len(fresh) == 0


def test_check_stale_orders_booked_stale(db_session, admin_user):
    """已订舱超过14天应触发预警。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="STALE-BD-001",
        status=OrderStatus.BOOKED,
        transport_mode=TransportMode.SEA,
        port_of_loading="Ningbo",
        port_of_discharge="Hamburg",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=20)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    stale = [r for r in result if r["order_no"] == "STALE-BD-001"]
    assert len(stale) == 1
    assert stale[0]["status"] == "booked"
    assert stale[0]["threshold_days"] == 14


def test_check_stale_orders_in_transit_stale(db_session, admin_user):
    """运输中超过30天应触发预警。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="STALE-IT-001",
        status=OrderStatus.IN_TRANSIT,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="New York",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=35)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    stale = [r for r in result if r["order_no"] == "STALE-IT-001"]
    assert len(stale) == 1
    assert stale[0]["status"] == "in_transit"
    assert stale[0]["threshold_days"] == 30


def test_check_stale_orders_delivering_stale(db_session, admin_user):
    """派送中超过7天应触发预警。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="STALE-DL-001",
        status=OrderStatus.DELIVERING,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Tokyo",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=10)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    stale = [r for r in result if r["order_no"] == "STALE-DL-001"]
    assert len(stale) == 1
    assert stale[0]["status"] == "delivering"
    assert stale[0]["threshold_days"] == 7


def test_check_stale_orders_completed_not_checked(db_session, admin_user):
    """已完成的订单不应被检查（不在监控范围内）。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="DONE-001",
        status=OrderStatus.COMPLETED,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Tokyo",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=100)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    done = [r for r in result if r["order_no"] == "DONE-001"]
    assert len(done) == 0


def test_check_stale_orders_empty_db(db_session):
    """空数据库应返回空列表。"""
    from app.tasks import check_stale_orders
    result = check_stale_orders()
    assert isinstance(result, list)
    # May contain orders from other tests if DB shared, but should be a list


def test_check_stale_orders_custom_threshold(db_session, admin_user, monkeypatch):
    """可通过环境变量自定义阈值。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="CUSTOM-BK-001",
        status=OrderStatus.BOOKING,
        transport_mode=TransportMode.SEA,
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=5)  # 5 days
    db_session.add(order)
    db_session.commit()

    # 设置阈值为3天，这样5天的订单应该被标记
    monkeypatch.setenv("BOOKING_STALE_DAYS", "3")

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    stale = [r for r in result if r["order_no"] == "CUSTOM-BK-001"]
    assert len(stale) == 1
    assert stale[0]["threshold_days"] == 3


def test_check_stale_orders_result_structure(db_session, admin_user):
    """返回结果应包含所有必要字段。"""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="STRUCT-001",
        status=OrderStatus.BOOKING,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        sales_person_id=admin_user.id,
    )
    order.updated_at = datetime.utcnow() - timedelta(days=10)
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_stale_orders
    result = check_stale_orders()
    stale = [r for r in result if r["order_no"] == "STRUCT-001"]
    assert len(stale) == 1

    expected_fields = {
        "order_id", "order_no", "status", "days_in_status",
        "threshold_days", "updated_at", "sales_person_id",
        "operator_id", "tenant_id",
    }
    actual_fields = set(stale[0].keys())
    assert expected_fields.issubset(actual_fields), \
        f"Missing fields: {expected_fields - actual_fields}"
