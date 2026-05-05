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


async def notify_system(message: str):
    """系统通知（广播）。"""
    await manager.send_to_all({
        "type": "system",
        "title": "系统通知",
        "message": message,
    })
