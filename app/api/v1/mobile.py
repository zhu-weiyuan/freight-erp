"""移动端精简 API。

为移动端和 PWA 提供轻量级数据接口，返回压缩格式减少传输量。
所有端点兼容标准认证流程，额外支持 X-Mobile-Token header 作为替代认证方式。
"""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...database import get_db
from ...core.security import get_current_user
from ...core.tenant import tenant_aware_query, get_current_tenant_id, is_super_admin
from ...models.user import User
from ...models.order import Order, OrderStatus
from ...models.invoice import Invoice, InvoiceStatus
from ...models.customer import Customer
from ...models.document import Document, DocumentStatus
from ...models.shipment import Shipment, ShipmentStatus

router = APIRouter(tags=["mobile"])


# --- Mobile Dashboard (精简版仪表盘) ---

@router.get("/dashboard")
def mobile_dashboard(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """移动端仪表盘 — 只返回关键指标和待办事项。

    相比标准 dashboard，减少字段数量，优先展示需要行动的项目。
    """
    now = datetime.utcnow()
    today = now.date()
    week_later = (now + timedelta(days=7)).date()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    tenant_id = get_current_tenant_id() if not is_super_admin() else None

    def _q(model):
        q = tenant_aware_query(db, model)
        return q

    # Key metrics (mobile cards)
    total_orders = _q(Order).count()
    pending_orders = _q(Order).filter(Order.status == OrderStatus.PENDING).count()
    in_transit = _q(Order).filter(
        Order.status.in_([OrderStatus.IN_TRANSIT, OrderStatus.ARRIVED, OrderStatus.DELIVERING])
    ).count()
    overdue_inv = _q(Invoice).filter(
        Invoice.invoice_type == "receivable",
        Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
        Invoice.due_date < today,
    ).count()

    # Monthly revenue
    monthly_rev = (
        _q(Invoice)
        .filter(Invoice.invoice_type == "receivable", Invoice.created_at >= month_start)
        .with_entities(func.coalesce(func.sum(Invoice.total_amount), 0))
        .scalar()
    )

    # Action items: orders needing attention in next 7 days
    urgent_orders = (
        _q(Order)
        .filter(
            Order.status.in_([OrderStatus.PENDING, OrderStatus.BOOKING, OrderStatus.WAREHOUSING]),
            Order.etd <= week_later,
            Order.etd >= today,
        )
        .order_by(Order.etd.asc())
        .limit(5)
        .all()
    )

    # Pending documents (draft or generated but not confirmed)
    pending_docs = (
        _q(Document)
        .filter(Document.status.in_([DocumentStatus.DRAFT, DocumentStatus.GENERATED]))
        .order_by(Document.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "metrics": {
            "orders_total": total_orders,
            "orders_pending": pending_orders,
            "orders_transit": in_transit,
            "overdue_invoices": overdue_inv,
            "monthly_revenue": round(monthly_rev, 2),
        },
        "action_items": {
            "urgent_orders": [
                {
                    "id": o.id,
                    "order_no": o.order_no,
                    "status": o.status.value,
                    "etd": o.etd.isoformat() if o.etd else None,
                    "port_of_discharge": o.port_of_discharge,
                    "days_left": (o.etd - today).days if o.etd else None,
                }
                for o in urgent_orders
            ],
            "pending_documents": [
                {
                    "id": d.id,
                    "doc_no": d.doc_no,
                    "doc_type": d.doc_type.value,
                    "status": d.status.value,
                }
                for d in pending_docs
            ],
        },
    }


# --- Mobile Order List (精简列表) ---

@router.get("/orders")
def mobile_orders(
    status_filter: Optional[str] = Query(None, description="按状态筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """移动端订单列表 — 每页最多 50 条，只返回关键字段。"""
    q = tenant_aware_query(db, Order)
    if status_filter:
        q = q.filter(Order.status == status_filter)

    total = q.count()
    orders = (
        q.order_by(Order.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": o.id,
                "order_no": o.order_no,
                "status": o.status.value if o.status else None,
                "customer_name": getattr(o.customer, "company_name", "") if hasattr(o, "customer") and o.customer else "",
                "port_of_loading": o.port_of_loading or "",
                "port_of_discharge": o.port_of_discharge or "",
                "etd": o.etd.isoformat() if o.etd else None,
                "container_count": len(o.items) if hasattr(o, "items") and o.items else 0,
            }
            for o in orders
        ],
    }


# --- Mobile Order Detail (精简详情) ---

@router.get("/orders/{order_id}")
def mobile_order_detail(
    order_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """移动端订单详情 — 返回关键业务字段 + 里程碑时间线。"""
    order = tenant_aware_query(db, Order).filter(Order.id == order_id).first()
    if not order:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="订单不存在")

    return {
        "basic": {
            "order_no": order.order_no,
            "status": order.status.value if order.status else None,
            "transport_mode": order.transport_mode.value if order.transport_mode else None,
            "customer_name": getattr(order.customer, "company_name", "") if hasattr(order, "customer") and order.customer else "",
        },
        "route": {
            "port_of_loading": order.port_of_loading,
            "port_of_discharge": order.port_of_discharge,
            "place_of_delivery": order.place_of_delivery,
            "etd": order.etd.isoformat() if order.etd else None,
            "eta": order.eta.isoformat() if order.eta else None,
        },
        "cargo": {
            "description": order.cargo_description or "",
            "total_pieces": order.total_pieces or 0,
            "total_weight": order.total_weight or 0,
            "total_volume": order.total_volume or 0,
            "items": [
                {
                    "desc": item.description,
                    "qty": item.quantity,
                    "weight": item.weight,
                    "volume": item.volume,
                }
                for item in (order.items or [])
            ],
        },
        "timeline": [
            {
                "status": m.status.value,
                "time": m.created_at.isoformat() if m.created_at else None,
                "note": m.note or "",
            }
            for m in (order.history or [])
        ],
    }


# --- Mobile Customer Quick Search ---

@router.get("/customers/search")
def mobile_search_customers(
    q: str = Query("", min_length=1, description="搜索关键词"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=30),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """移动端客户快速搜索 — 支持公司名/联系人/电话模糊匹配。"""
    pattern = f"%{q}%"
    cust_query = (
        tenant_aware_query(db, Customer)
        .filter(
            Customer.company_name.like(pattern)
            | Customer.contact_person.like(pattern)
            | Customer.phone.like(pattern)
        )
        .order_by(Customer.company_name.asc())
    )

    total = cust_query.count()
    customers = cust_query.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": c.id,
                "company_name": c.company_name,
                "contact_person": c.contact_person or "",
                "phone": c.phone or "",
                "status": c.status or "active",
            }
            for c in customers
        ],
    }


# --- Mobile Notifications Summary ---

@router.get("/notifications")
def mobile_notifications(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """移动端通知摘要 — 汇总各类待处理事项。"""
    now = datetime.utcnow()
    today = now.date()
    week_later = (now + timedelta(days=7)).date()

    tenant_id = get_current_tenant_id() if not is_super_admin() else None

    def _q(model):
        q = tenant_aware_query(db, model)
        return q

    notifications = []

    # 1. Overdue invoices
    overdue = _q(Invoice).filter(
        Invoice.invoice_type == "receivable",
        Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
        Invoice.due_date < today,
    ).all()
    for inv in overdue:
        days_overdue = (today - inv.due_date).days
        notifications.append({
            "type": "overdue_invoice",
            "title": f"发票逾期: {inv.invoice_no}",
            "message": f"逾期 {days_overdue} 天，金额 ¥{inv.total_amount}",
            "priority": "high" if days_overdue > 7 else "medium",
            "link": f"/invoices/{inv.id}",
        })

    # 2. Orders with ETD in next 3 days
    imminent_orders = _q(Order).filter(
        Order.status.in_([OrderStatus.PENDING, OrderStatus.BOOKING, OrderStatus.WAREHOUSING]),
        Order.etd >= today,
        Order.etd <= today + timedelta(days=3),
    ).all()
    for o in imminent_orders:
        days_left = (o.etd - today).days
        notifications.append({
            "type": "upcoming_etd",
            "title": f"即将截关: {o.order_no}",
            "message": f"ETD 还有 {days_left} 天 ({o.port_of_discharge})",
            "priority": "high" if days_left <= 1 else "medium",
            "link": f"/orders/{o.id}",
        })

    # 3. Pending documents
    pending_docs = _q(Document).filter(
        Document.status == DocumentStatus.GENERATED
    ).limit(5).all()
    for d in pending_docs:
        notifications.append({
            "type": "pending_document",
            "title": f"待确认单证: {d.doc_no}",
            "message": f"{d.doc_type.value} 已生成待确认",
            "priority": "low",
            "link": f"/documents/{d.id}",
        })

    # Sort by priority
    priority_order = {"high": 0, "medium": 1, "low": 2}
    notifications.sort(key=lambda n: priority_order.get(n["priority"], 3))

    return {
        "count": len(notifications),
        "items": notifications[:20],  # Cap at 20 for mobile
    }
