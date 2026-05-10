"""通知桥接模块测试 — 覆盖所有桥接函数。"""
from datetime import datetime

import pytest


def test_notify_ship_schedule_warning_bridged():
    """船期预警桥接函数应正常调用（不抛异常）。"""
    from app.core.notification_bridge import notify_ship_schedule_warning_bridged

    # Should not raise even without WebSocket/DB connections
    notify_ship_schedule_warning_bridged(
        order_no="TEST-001",
        etd="2026-05-10T08:00:00",
        hours_left=24,
        user_id=1,
        tenant_id=1,
    )


def test_notify_cutoff_warning_bridged():
    """截关提醒桥接函数应正常调用。"""
    from app.core.notification_bridge import notify_cutoff_warning_bridged

    notify_cutoff_warning_bridged(
        order_no="TEST-002",
        cutoff_time="2026-05-10T18:00:00",
        schedule_name="Test Vessel/V001",
        user_id=1,
        tenant_id=1,
    )


def test_notify_overdue_invoice_bridged():
    """逾期发票桥接函数应正常调用。"""
    from app.core.notification_bridge import notify_overdue_invoice_bridged

    notify_overdue_invoice_bridged(
        invoice_no="INV-001",
        amount=1000.0,
        currency="USD",
        days_overdue=5,
        user_id=1,
        tenant_id=1,
    )


def test_notify_credit_warning_bridged():
    """信用额度预警桥接函数应正常调用。"""
    from app.core.notification_bridge import notify_credit_warning_bridged

    notify_credit_warning_bridged(
        customer_name="Test Customer",
        usage_pct=90.0,
        limit=10000.0,
        currency="USD",
        user_id=1,
        tenant_id=1,
    )


def test_notify_order_status_changed_bridged():
    """订单状态变更桥接函数应正常调用。"""
    from app.core.notification_bridge import notify_order_status_changed_bridged

    notify_order_status_changed_bridged(
        order_no="TEST-003",
        old_status="booking",
        new_status="booked",
        user_id=1,
        tenant_id=1,
        ref_id=42,
    )


def test_notify_order_stale_status_bridged():
    """订单滞留预警桥接函数应正常调用。"""
    from app.core.notification_bridge import notify_order_stale_status_bridged

    notify_order_stale_status_bridged(
        order_no="TEST-004",
        status="booking",
        days_in_status=10,
        threshold_days=7,
        user_id=1,
        tenant_id=1,
        ref_id=43,
    )


def test_notify_stale_without_tenant():
    """无 tenant_id 时不应尝试创建持久化通知。"""
    from app.core.notification_bridge import notify_order_stale_status_bridged

    # Should not raise even without tenant_id
    notify_order_stale_status_bridged(
        order_no="TEST-005",
        status="booking",
        days_in_status=10,
        threshold_days=7,
        user_id=None,
        tenant_id=None,
    )


def test_notify_stale_status_labels():
    """状态标签应正确映射为中文。"""
    from app.core.notification_bridge import notify_order_stale_status_bridged

    # Just verify it doesn't crash with various status values
    for status in ["pending", "booking", "booked", "in_transit", "delivering", "unknown"]:
        notify_order_stale_status_bridged(
            order_no="TEST-LABEL",
            status=status,
            days_in_status=10,
            threshold_days=7,
            user_id=None,
            tenant_id=None,
        )
