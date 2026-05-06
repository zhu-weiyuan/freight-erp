"""仪表盘路由。"""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...database import get_db
from ...core.security import get_current_user
from ...core.tenant import get_current_tenant_id, is_super_admin
from ...models.user import User
from ...models.order import Order, OrderStatus
from ...models.invoice import Invoice, InvoiceStatus
from ...models.customer import Customer
from ...models.shipment import Shipment

router = APIRouter()


@router.get("/")
def get_dashboard(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    """仪表盘数据概览。"""
    now = datetime.utcnow()
    today = now.date()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Tenant filter (skip for super_admin)
    tenant_id = get_current_tenant_id() if not is_super_admin() else None

    def _tenant_filter(q, model):
        """Apply tenant filter to query if needed."""
        if tenant_id and hasattr(model, 'tenant_id'):
            return q.filter(model.tenant_id == tenant_id)
        return q

    # Order stats
    total_orders = _tenant_filter(db.query(func.count(Order.id)), Order).scalar() or 0
    pending_orders = _tenant_filter(db.query(func.count(Order.id)).filter(Order.status == OrderStatus.PENDING), Order).scalar() or 0
    in_transit_orders = _tenant_filter(db.query(func.count(Order.id)).filter(
        Order.status.in_([OrderStatus.IN_TRANSIT, OrderStatus.ARRIVED, OrderStatus.DELIVERING])
    ), Order).scalar() or 0

    # Customer stats
    total_customers = _tenant_filter(db.query(func.count(Customer.id)), Customer).scalar() or 0
    active_customers = _tenant_filter(db.query(func.count(Customer.id)).filter(Customer.status == "active"), Customer).scalar() or 0

    # Financial stats (this month)
    monthly_receivable = _tenant_filter(
        db.query(func.sum(Invoice.total_amount))
        .filter(
            Invoice.invoice_type == "receivable",
            Invoice.created_at >= month_start,
        ), Invoice
    ).scalar() or 0
    monthly_paid = _tenant_filter(
        db.query(func.sum(Invoice.paid_amount))
        .filter(
            Invoice.invoice_type == "receivable",
            Invoice.created_at >= month_start,
        ), Invoice
    ).scalar() or 0

    # Overdue invoices
    overdue_count = _tenant_filter(
        db.query(func.count(Invoice.id))
        .filter(
            Invoice.invoice_type == "receivable",
            Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
            Invoice.due_date < today,
        ), Invoice
    ).scalar() or 0

    # Recent orders (last 10)
    recent_orders = (
        _tenant_filter(db.query(Order), Order)
        .order_by(Order.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "summary": {
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "in_transit_orders": in_transit_orders,
            "total_customers": total_customers,
            "active_customers": active_customers,
            "monthly_receivable": round(monthly_receivable, 2),
            "monthly_paid": round(monthly_paid, 2),
            "overdue_invoices": overdue_count,
        },
        "recent_orders": [
            {
                "id": o.id,
                "order_no": o.order_no,
                "status": o.status.value if o.status else None,
                "transport_mode": o.transport_mode.value if o.transport_mode else None,
                "port_of_loading": o.port_of_loading,
                "port_of_discharge": o.port_of_discharge,
                "etd": o.etd.isoformat() if o.etd else None,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in recent_orders
        ],
    }
