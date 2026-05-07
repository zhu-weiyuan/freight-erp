"""WebSocket 通知服务。"""
from typing import Optional
from .websocket import manager


async def notify_order_status_changed(order_no: str, old_status: str, new_status: str, user_id: Optional[int] = None):
    """订单状态变更通知。"""
    message = {
        "type": "order",
        "title": f"订单状态变更",
        "message": f"订单 {order_no} 状态从 '{old_status}' 变更为 '{new_status}'",
        "orderId": user_id,
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_invoice_created(invoice_no: str, amount: float, currency: str = "USD", user_id: Optional[int] = None):
    """发票创建通知。"""
    message = {
        "type": "invoice",
        "title": f"新发票",
        "message": f"发票 {invoice_no} 已创建，金额 {currency} {amount:.2f}",
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_shipment_updated(shipment_no: str, event: str, user_id: Optional[int] = None):
    """货运状态更新通知。"""
    message = {
        "type": "shipment",
        "title": f"货运更新",
        "message": f"货运 {shipment_no}: {event}",
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_document_generated(doc_no: str, doc_type: str, user_id: Optional[int] = None):
    """单证生成通知。"""
    type_names = {
        "bill_of_lading": "提单",
        "commercial_invoice": "商业发票",
        "packing_list": "装箱单",
        "customs_declaration": "报关委托书",
    }
    type_name = type_names.get(doc_type, doc_type)
    message = {
        "type": "document",
        "title": f"{type_name}已生成",
        "message": f"单证 {doc_no} ({type_name}) 已生成，可以下载",
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_ship_schedule_warning(order_no: str, etd: str, hours_left: int, user_id: Optional[int] = None):
    """船期到期预警通知。"""
    message = {
        "type": "schedule_warning",
        "title": f"⚠️ 船期即将到期",
        "message": f"订单 {order_no} 预计离港时间剩余 {hours_left} 小时 ({etd})，请及时处理",
        "orderNo": order_no,
        "hoursLeft": hours_left,
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_cutoff_warning(order_no: str, cutoff_time: str, schedule_name: str = "", user_id: Optional[int] = None):
    """截关提醒通知。"""
    label = f" ({schedule_name})" if schedule_name else ""
    message = {
        "type": "cutoff_warning",
        "title": f"⚠️ 截关提醒",
        "message": f"订单 {order_no}{label} 即将截关，截止时间: {cutoff_time}",
        "orderNo": order_no,
        "cutoffTime": cutoff_time,
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_overdue_invoice(invoice_no: str, amount: float, currency: str = "USD", days_overdue: int = 0, user_id: Optional[int] = None):
    """逾期发票通知。"""
    message = {
        "type": "overdue_invoice",
        "title": f"🔴 发票逾期",
        "message": f"发票 {invoice_no} 已逾期 {days_overdue} 天，金额 {currency} {amount:.2f}",
        "invoiceNo": invoice_no,
        "daysOverdue": days_overdue,
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_credit_warning(customer_name: str, usage_pct: float, limit: float, currency: str = "USD", user_id: Optional[int] = None):
    """信用额度预警通知。"""
    message = {
        "type": "credit_warning",
        "title": f"⚠️ 信用额度预警",
        "message": f"客户 {customer_name} 信用额度使用率已达 {usage_pct:.0f}% ({currency} {limit:,.2f})",
        "usagePct": round(usage_pct, 1),
    }
    if user_id:
        await manager.send_to_user(user_id, message)
    else:
        await manager.send_to_all(message)


async def notify_system(message: str):
    """系统通知（广播）。"""
    await manager.send_to_all({
        "type": "system",
        "title": "系统通知",
        "message": message,
    })


# ── Sync wrappers for use in non-async contexts (tasks, services) ──

def _fire_and_forget(coro):
    """Run an async notification coroutine without blocking.
    
    Uses asyncio.run() in a fire-and-forget pattern. If the WebSocket
    manager has no active connections, it silently does nothing.
    Errors are swallowed — notifications are best-effort.
    """
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    try:
        if loop is not None:
            # We're inside an async context (e.g., during request handling)
            asyncio.ensure_future(coro, loop=loop)
        else:
            # Sync context (e.g., background task) — run in fresh event loop
            asyncio.run(coro)
    except Exception:
        pass  # Best-effort notifications


def notify_order_status_changed_sync(order_no: str, old_status: str, new_status: str, user_id=None):
    """Sync wrapper for notify_order_status_changed."""
    _fire_and_forget(notify_order_status_changed(order_no, old_status, new_status, user_id))


def notify_invoice_created_sync(invoice_no: str, amount: float, currency="USD", user_id=None):
    """Sync wrapper for notify_invoice_created."""
    _fire_and_forget(notify_invoice_created(invoice_no, amount, currency, user_id))


def notify_shipment_updated_sync(shipment_no: str, event: str, user_id=None):
    """Sync wrapper for notify_shipment_updated."""
    _fire_and_forget(notify_shipment_updated(shipment_no, event, user_id))


def notify_document_generated_sync(doc_no: str, doc_type: str, user_id=None):
    """Sync wrapper for notify_document_generated."""
    _fire_and_forget(notify_document_generated(doc_no, doc_type, user_id))


def notify_ship_schedule_warning_sync(order_no: str, etd: str, hours_left: int, user_id=None):
    """Sync wrapper for notify_ship_schedule_warning."""
    _fire_and_forget(notify_ship_schedule_warning(order_no, etd, hours_left, user_id))


def notify_cutoff_warning_sync(order_no: str, cutoff_time: str, schedule_name="", user_id=None):
    """Sync wrapper for notify_cutoff_warning."""
    _fire_and_forget(notify_cutoff_warning(order_no, cutoff_time, schedule_name, user_id))


def notify_overdue_invoice_sync(invoice_no: str, amount: float, currency="USD", days_overdue=0, user_id=None):
    """Sync wrapper for notify_overdue_invoice."""
    _fire_and_forget(notify_overdue_invoice(invoice_no, amount, currency, days_overdue, user_id))


def notify_credit_warning_sync(customer_name: str, usage_pct: float, limit: float, currency="USD", user_id=None):
    """Sync wrapper for notify_credit_warning."""
    _fire_and_forget(notify_credit_warning(customer_name, usage_pct, limit, currency, user_id))
