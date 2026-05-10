"""通知桥接模块 — 将 WebSocket 实时通知与持久化通知记录联动。

当后台任务（tasks.py）发出预警时，同时：
1. 推送 WebSocket 实时消息（给在线用户）
2. 写入 Notification 持久化记录（供离线后查看）

使用方式：
    from app.core.notification_bridge import notify_ship_schedule_warning_bridged
    notify_ship_schedule_warning_bridged(order_no="FF001", etd="2026-05-10T08:00:00", hours_left=24, user_id=3, tenant_id=1)
"""
from datetime import datetime
from typing import Optional

from .websocket import manager
from ..database import SessionLocal


def _create_persistent_notification(
    tenant_id: int,
    user_id: Optional[int],
    type_: str,
    title: str,
    message: str,
    ref_type: Optional[str] = None,
    ref_id: Optional[int] = None,
):
    """创建持久化通知记录（独立 DB session）。"""
    from ..services.notification_service import NotificationService
    db = SessionLocal()
    try:
        service = NotificationService(db)
        service.create(
            tenant_id=tenant_id,
            user_id=user_id,
            type_=type_,
            title=title,
            message=message,
            ref_type=ref_type,
            ref_id=ref_id,
        )
        db.commit()
    except Exception:
        # 持久化通知失败不影响 WebSocket 推送
        pass
    finally:
        db.close()


def _push_websocket(type_: str, title: str, message: str, user_id: Optional[int], extra: dict = None):
    """推送 WebSocket 实时消息。"""
    ws_message = {
        "type": type_,
        "title": title,
        "message": message,
    }
    if extra:
        ws_message.update(extra)

    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    async def _send():
        if user_id:
            await manager.send_to_user(user_id, ws_message)
        else:
            await manager.send_to_all(ws_message)

    try:
        if loop is not None:
            asyncio.ensure_future(_send(), loop=loop)
        else:
            asyncio.run(_send())
    except Exception:
        pass  # Best-effort


def notify_ship_schedule_warning_bridged(
    order_no: str,
    etd: str,
    hours_left: int,
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
):
    """船期到期预警 — 同时推送 WebSocket + 持久化。"""
    message = f"订单 {order_no} 预计离港时间剩余 {hours_left} 小时 ({etd})，请及时处理"
    title = "⚠️ 船期即将到期"

    # WebSocket
    _push_websocket(
        "schedule_warning", title, message, user_id,
        extra={"orderNo": order_no, "hoursLeft": hours_left}
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="schedule_warning",
            title=title,
            message=message,
            ref_type="order",
        )


def notify_cutoff_warning_bridged(
    order_no: str,
    cutoff_time: str,
    schedule_name: str = "",
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
):
    """截关提醒 — 同时推送 WebSocket + 持久化。"""
    label = f" ({schedule_name})" if schedule_name else ""
    message = f"订单 {order_no}{label} 即将截关，截止时间: {cutoff_time}"
    title = "⚠️ 截关提醒"

    # WebSocket
    _push_websocket(
        "cutoff_warning", title, message, user_id,
        extra={"orderNo": order_no, "cutoffTime": cutoff_time}
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="cutoff_warning",
            title=title,
            message=message,
            ref_type="order",
        )


def notify_overdue_invoice_bridged(
    invoice_no: str,
    amount: float,
    currency: str = "USD",
    days_overdue: int = 0,
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
):
    """逾期发票通知 — 同时推送 WebSocket + 持久化。"""
    message = f"发票 {invoice_no} 已逾期 {days_overdue} 天，金额 {currency} {amount:.2f}"
    title = "🔴 发票逾期"

    # WebSocket
    _push_websocket(
        "overdue_invoice", title, message, user_id,
        extra={"invoiceNo": invoice_no, "daysOverdue": days_overdue}
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="overdue_invoice",
            title=title,
            message=message,
            ref_type="invoice",
        )


def notify_credit_warning_bridged(
    customer_name: str,
    usage_pct: float,
    limit: float,
    currency: str = "USD",
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
):
    """信用额度预警 — 同时推送 WebSocket + 持久化。"""
    message = f"客户 {customer_name} 信用额度使用率已达 {usage_pct:.0f}% ({currency} {limit:,.2f})"
    title = "⚠️ 信用额度预警"

    # WebSocket
    _push_websocket(
        "credit_warning", title, message, user_id,
        extra={"usagePct": round(usage_pct, 1)}
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="credit_warning",
            title=title,
            message=message,
            ref_type="customer",
        )


def notify_order_status_changed_bridged(
    order_no: str,
    old_status: str,
    new_status: str,
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
    ref_id: Optional[int] = None,
):
    """订单状态变更 — 同时推送 WebSocket + 持久化。"""
    message = f"订单 {order_no} 状态从 '{old_status}' 变更为 '{new_status}'"
    title = "订单状态变更"

    # WebSocket
    _push_websocket(
        "order", title, message, user_id,
        extra={"orderId": ref_id}
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="order",
            title=title,
            message=message,
            ref_type="order",
            ref_id=ref_id,
        )


def notify_order_stale_status_bridged(
    order_no: str,
    status: str,
    days_in_status: int,
    threshold_days: int,
    user_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
    ref_id: Optional[int] = None,
):
    """订单滞留状态预警 — 同时推送 WebSocket + 持久化。

    Args:
        order_no: 订单号
        status: 当前滞留的状态
        days_in_status: 已滞留天数
        threshold_days: 预警阈值（天）
        user_id: 目标用户ID（通常为销售人员或操作人员）
        tenant_id: 租户ID
        ref_id: 关联订单ID
    """
    status_labels = {
        "pending": "待处理",
        "booking": "订舱中",
        "booked": "已订舱",
        "pickup_scheduled": "拖车已安排",
        "customs_declared": "已报关",
        "loaded": "已装船/装机",
        "in_transit": "运输中",
        "arrived": "已到港",
        "customs_cleared": "已清关",
        "delivering": "派送中",
    }
    status_cn = status_labels.get(status, status)

    message = f"订单 {order_no} 在「{status_cn}」状态已停留 {days_in_status} 天（阈值: {threshold_days} 天），请关注"
    title = "⚠️ 订单滞留预警"

    # WebSocket
    _push_websocket(
        "stale_order", title, message, user_id,
        extra={
            "orderNo": order_no,
            "status": status,
            "daysInStatus": days_in_status,
            "thresholdDays": threshold_days,
        }
    )

    # Persistent
    if tenant_id:
        _create_persistent_notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type_="stale_order",
            title=title,
            message=message,
            ref_type="order",
            ref_id=ref_id,
        )
