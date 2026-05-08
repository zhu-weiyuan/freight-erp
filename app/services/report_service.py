"""数据分析报表服务层。"""
import io
import json
from datetime import date, datetime, timedelta
from typing import List, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from sqlalchemy import func
import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..models.customer import Customer
from ..models.order import Order, OrderStatus
from ..models.invoice import Invoice, InvoiceType
from ..models.shipment import Shipment
from ..models.user import User


# ─── 客户收入分析 ─────────────────────────────────────────────

def generate_customer_revenue_report(
    db: Session,
    start_date: date,
    end_date: date,
    min_order_count: int = 0,
    sort_by: str = "revenue",
    limit: int = 50,
) -> dict:
    """按客户维度统计收入、成本、利润。"""

    # ── Single-pass aggregation: no N+1 ────────────────────────
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

    # Aggregate receivable invoices by customer_id in one query
    recv_agg = (
        db.query(
            Invoice.customer_id.label("cid"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
            func.coalesce(func.sum(Invoice.paid_amount), 0).label("paid"),
        )
        .filter(
            Invoice.invoice_type == InvoiceType.RECEIVABLE,
            Invoice.invoice_date >= start_date,
            Invoice.invoice_date <= end_date,
        )
        .group_by(Invoice.customer_id)
        .subquery()
    )

    # Aggregate payable invoices by customer_id in one query
    pay_agg = (
        db.query(
            Invoice.customer_id.label("cid"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("payable"),
        )
        .filter(
            Invoice.invoice_type == InvoiceType.PAYABLE,
            Invoice.invoice_date >= start_date,
            Invoice.invoice_date <= end_date,
        )
        .group_by(Invoice.customer_id)
        .subquery()
    )

    # Aggregate order counts by shipper in one query
    order_agg = (
        db.query(
            Order.shipper_id.label("cid"),
            func.count(Order.id).label("cnt"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
        )
        .group_by(Order.shipper_id)
        .subquery()
    )

    # Join everything in a single query
    combined = (
        db.query(
            Customer.id.label("customer_id"),
            Customer.name.label("customer_name"),
            func.coalesce(order_agg.c.cnt, 0).label("order_count"),
            func.coalesce(recv_agg.c.recv, 0).label("total_receivable"),
            func.coalesce(recv_agg.c.paid, 0).label("total_paid"),
            func.coalesce(pay_agg.c.payable, 0).label("total_payable"),
        )
        .outerjoin(order_agg, Customer.id == order_agg.c.cid)
        .outerjoin(recv_agg, Customer.id == recv_agg.c.cid)
        .outerjoin(pay_agg, Customer.id == pay_agg.c.cid)
        .all()
    )

    items: List[dict] = []
    for row in combined:
        if row.order_count < min_order_count:
            continue
        profit = row.total_receivable - row.total_payable
        avg_order_value = row.total_receivable / row.order_count if row.order_count > 0 else 0
        items.append({
            "customer_id": row.customer_id,
            "customer_name": row.customer_name,
            "order_count": row.order_count,
            "total_receivable": round(row.total_receivable, 2),
            "total_paid": round(row.total_paid, 2),
            "total_payable": round(row.total_payable, 2),
            "profit": round(profit, 2),
            "avg_order_value": round(avg_order_value, 2),
        })

    # Sort
    sort_key_map = {
        "revenue": lambda x: x["total_receivable"],
        "order_count": lambda x: x["order_count"],
        "profit": lambda x: x["profit"],
    }
    items.sort(key=sort_key_map.get(sort_by, sort_key_map["revenue"]), reverse=True)
    items = items[:limit]

    total_receivable = sum(i["total_receivable"] for i in items)
    total_payable = sum(i["total_payable"] for i in items)
    total_profit = sum(i["profit"] for i in items)

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_customers": len(items),
        "total_receivable": round(total_receivable, 2),
        "total_payable": round(total_payable, 2),
        "total_profit": round(total_profit, 2),
        "items": items,
    }


# ─── 航线货量分析 ─────────────────────────────────────────────

def generate_route_volume_report(
    db: Session,
    start_date: date,
    end_date: date,
    transport_mode: Optional[str] = None,
    sort_by: str = "volume",
    limit: int = 50,
) -> dict:
    """按航线维度统计货量、收入。"""

    mode_filter = []
    if transport_mode:
        from ..models.order import TransportMode
        try:
            mode_filter.append(Order.transport_mode == TransportMode[transport_mode.upper()])
        except KeyError:
            pass

    date_filter = [
        Order.created_at >= datetime.combine(start_date, datetime.min.time()),
        Order.created_at < datetime.combine(end_date, datetime.max.time()) + timedelta(days=1),
    ]

    # Group by route
    routes = (
        db.query(
            Order.port_of_loading,
            Order.port_of_discharge,
            Order.transport_mode,
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.container_count), 0).label("total_containers"),
            func.coalesce(func.sum(Order.total_weight), 0).label("total_weight"),
            func.coalesce(func.sum(Order.total_volume), 0).label("total_volume"),
        )
        .filter(*date_filter, *mode_filter)
        .group_by(
            Order.port_of_loading,
            Order.port_of_discharge,
            Order.transport_mode,
        )
        .all()
    )

    # ── Pre-aggregate revenue & transit per route in single queries ──
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

    # Revenue by (port_of_loading, port_of_discharge) — one query
    revenue_agg = (
        db.query(
            Order.port_of_loading,
            Order.port_of_discharge,
            func.coalesce(func.sum(Invoice.total_amount), 0).label("revenue"),
        )
        .outerjoin(
            Invoice,
            (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.RECEIVABLE),
        )
        .filter(*date_filter, *mode_filter)
        .group_by(Order.port_of_loading, Order.port_of_discharge)
        .subquery()
    )

    # Avg transit days by route — one query
    transit_agg = (
        db.query(
            Order.port_of_loading,
            Order.port_of_discharge,
            func.avg(
                (Shipment.arrived_at - Shipment.departed_at).cast(sa.Float) / 86400.0
            ).label("avg_transit"),
        )
        .join(Shipment, Shipment.order_id == Order.id)
        .filter(
            *date_filter,
            *mode_filter,
            Shipment.departed_at != None,
            Shipment.arrived_at != None,
        )
        .group_by(Order.port_of_loading, Order.port_of_discharge)
        .subquery()
    )

    items: List[dict] = []
    total_orders = 0

    for row in routes:
        # Lookup pre-aggregated values
        rev_row = (
            db.query(revenue_agg.c.revenue)
            .filter(
                revenue_agg.c.port_of_loading == row.port_of_loading,
                revenue_agg.c.port_of_discharge == row.port_of_discharge,
            )
            .first()
        )
        total_revenue = (rev_row.revenue or 0) if rev_row else 0

        tr_row = (
            db.query(transit_agg.c.avg_transit)
            .filter(
                transit_agg.c.port_of_loading == row.port_of_loading,
                transit_agg.c.port_of_discharge == row.port_of_discharge,
            )
            .first()
        )
        avg_transit = round(tr_row.avg_transit, 1) if tr_row and tr_row.avg_transit else None

        total_orders += row.order_count
        items.append({
            "port_of_loading": row.port_of_loading or "",
            "port_of_discharge": row.port_of_discharge or "",
            "transport_mode": row.transport_mode.value if row.transport_mode else "",
            "order_count": row.order_count,
            "total_containers": int(row.total_containers),
            "total_weight": round(row.total_weight, 2),
            "total_volume": round(row.total_volume, 2),
            "total_revenue": round(total_revenue, 2),
            "avg_transit_days": avg_transit,
        })

    # Sort
    sort_key_map = {
        "volume": lambda x: x["total_volume"],
        "revenue": lambda x: x["total_revenue"],
        "order_count": lambda x: x["order_count"],
        "profit": lambda x: x["total_revenue"],  # simplified
    }
    items.sort(key=sort_key_map.get(sort_by, sort_key_map["volume"]), reverse=True)
    items = items[:limit]

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_routes": len(items),
        "total_orders": total_orders,
        "items": items,
    }


# ─── 利润分析 ─────────────────────────────────────────────

def generate_profit_report(
    db: Session,
    start_date: date,
    end_date: date,
    dimension: str = "customer",
    currency: Optional[str] = None,
) -> dict:
    """多维度利润分析。"""

    items: List[dict] = []
    grand_receivable = 0.0
    grand_payable = 0.0

    if dimension == "customer":
        # ── Single-pass aggregation via subqueries (no N+1) ──────
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

        recv_agg = (
            db.query(
                Invoice.customer_id.label("cid"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
            )
            .filter(
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
                Invoice.invoice_date >= start_date,
                Invoice.invoice_date <= end_date,
            )
            .group_by(Invoice.customer_id)
            .subquery()
        )
        pay_agg = (
            db.query(
                Invoice.customer_id.label("cid"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("pay"),
            )
            .filter(
                Invoice.invoice_type == InvoiceType.PAYABLE,
                Invoice.invoice_date >= start_date,
                Invoice.invoice_date <= end_date,
            )
            .group_by(Invoice.customer_id)
            .subquery()
        )
        order_agg = (
            db.query(
                Order.shipper_id.label("cid"),
                func.count(Order.id).label("cnt"),
            )
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .group_by(Order.shipper_id)
            .subquery()
        )

        combined = (
            db.query(
                Customer.id.label("cid"),
                Customer.name.label("cname"),
                func.coalesce(recv_agg.c.recv, 0).label("recv"),
                func.coalesce(pay_agg.c.pay, 0).label("pay"),
                func.coalesce(order_agg.c.cnt, 0).label("cnt"),
            )
            .outerjoin(recv_agg, Customer.id == recv_agg.c.cid)
            .outerjoin(pay_agg, Customer.id == pay_agg.c.cid)
            .outerjoin(order_agg, Customer.id == order_agg.c.cid)
            .all()
        )

        for row in combined:
            if row.recv == 0 and row.pay == 0:
                continue
            profit = row.recv - row.pay
            margin = (profit / row.recv * 100) if row.recv > 0 else 0
            grand_receivable += row.recv
            grand_payable += row.pay
            items.append({
                "dimension_key": str(row.cid),
                "dimension_label": row.cname,
                "receivable": round(row.recv, 2),
                "payable": round(row.pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": row.cnt,
            })

    elif dimension == "route":
        # ── Single-pass aggregation via subqueries (no N+1) ──────
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

        recv_agg = (
            db.query(
                Order.port_of_loading,
                Order.port_of_discharge,
                func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
                func.count(Order.id).label("cnt"),
            )
            .outerjoin(
                Invoice,
                (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.RECEIVABLE),
            )
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .group_by(Order.port_of_loading, Order.port_of_discharge)
            .subquery()
        )
        pay_agg = (
            db.query(
                Order.port_of_loading,
                Order.port_of_discharge,
                func.coalesce(func.sum(Invoice.total_amount), 0).label("pay"),
            )
            .outerjoin(
                Invoice,
                (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.PAYABLE),
            )
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .group_by(Order.port_of_loading, Order.port_of_discharge)
            .subquery()
        )

        combined = (
            db.query(
                recv_agg.c.port_of_loading,
                recv_agg.c.port_of_discharge,
                func.coalesce(recv_agg.c.recv, 0).label("recv"),
                func.coalesce(pay_agg.c.pay, 0).label("pay"),
                recv_agg.c.cnt,
            )
            .outerjoin(
                pay_agg,
                (recv_agg.c.port_of_loading == pay_agg.c.port_of_loading) &
                (recv_agg.c.port_of_discharge == pay_agg.c.port_of_discharge),
            )
            .all()
        )

        for row in combined:
            profit = row.recv - row.pay
            margin = (profit / row.recv * 100) if row.recv > 0 else 0
            grand_receivable += row.recv
            grand_payable += row.pay
            items.append({
                "dimension_key": f"{row.port_of_loading}/{row.port_of_discharge}",
                "dimension_label": f"{row.port_of_loading} → {row.port_of_discharge}",
                "receivable": round(row.recv, 2),
                "payable": round(row.pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": row.cnt,
            })

    elif dimension == "monthly":
        # ── Single-pass aggregation by month (no N+1) ───────────
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

        # Use strftime for cross-database compatibility (SQLite + PostgreSQL)
        month_col = func.strftime("%Y-%m", Order.created_at)

        recv_agg = (
            db.query(
                month_col.label("month"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
                func.count(Order.id).label("cnt"),
            )
            .outerjoin(
                Invoice,
                (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.RECEIVABLE),
            )
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .group_by(month_col)
            .subquery()
        )
        pay_agg = (
            db.query(
                month_col.label("month"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("pay"),
            )
            .outerjoin(
                Invoice,
                (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.PAYABLE),
            )
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .group_by(month_col)
            .subquery()
        )

        combined = (
            db.query(
                recv_agg.c.month,
                func.coalesce(recv_agg.c.recv, 0).label("recv"),
                func.coalesce(pay_agg.c.pay, 0).label("pay"),
                recv_agg.c.cnt,
            )
            .outerjoin(pay_agg, recv_agg.c.month == pay_agg.c.month)
            .order_by(recv_agg.c.month.asc())
            .all()
        )

        for row in combined:
            month_str = str(row.month) if row.month else ""
            profit = row.recv - row.pay
            margin = (profit / row.recv * 100) if row.recv > 0 else 0
            grand_receivable += row.recv
            grand_payable += row.pay
            items.append({
                "dimension_key": month_str,
                "dimension_label": month_str,
                "receivable": round(row.recv, 2),
                "payable": round(row.pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": row.cnt,
            })

    elif dimension == "order":
        # ── Single-pass aggregation by order (no N+1) ───────────
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

        recv_agg = (
            db.query(
                Invoice.order_id.label("oid"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
            )
            .filter(Invoice.invoice_type == InvoiceType.RECEIVABLE)
            .group_by(Invoice.order_id)
            .subquery()
        )
        pay_agg = (
            db.query(
                Invoice.order_id.label("oid"),
                func.coalesce(func.sum(Invoice.total_amount), 0).label("pay"),
            )
            .filter(Invoice.invoice_type == InvoiceType.PAYABLE)
            .group_by(Invoice.order_id)
            .subquery()
        )

        combined = (
            db.query(
                Order.id,
                Order.order_no,
                func.coalesce(recv_agg.c.recv, 0).label("recv"),
                func.coalesce(pay_agg.c.pay, 0).label("pay"),
            )
            .outerjoin(recv_agg, Order.id == recv_agg.c.oid)
            .outerjoin(pay_agg, Order.id == pay_agg.c.oid)
            .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
            .all()
        )

        for row in combined:
            profit = row.recv - row.pay
            margin = (profit / row.recv * 100) if row.recv > 0 else 0
            grand_receivable += row.recv
            grand_payable += row.pay
            items.append({
                "dimension_key": row.order_no,
                "dimension_label": row.order_no,
                "receivable": round(row.recv, 2),
                "payable": round(row.pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": 1,
            })

    total_profit = grand_receivable - grand_payable
    avg_margin = (total_profit / grand_receivable * 100) if grand_receivable > 0 else 0

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "dimension": dimension,
        "total_receivable": round(grand_receivable, 2),
        "total_payable": round(grand_payable, 2),
        "total_profit": round(total_profit, 2),
        "avg_margin_pct": round(avg_margin, 2),
        "items": items,
    }


# ─── 月度汇总 ─────────────────────────────────────────────

def generate_monthly_summary(
    db: Session,
    start_date: date,
    end_date: date,
) -> dict:
    """月度业务汇总。"""

    # ── Single-pass aggregation by month (no N+1) ───────────
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

    # SQLite-compatible: extract year-month as string for grouping via strftime
    month_col = func.strftime("%Y-%m", Order.created_at)

    recv_agg = (
        db.query(
            month_col.label("month"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
            func.count(Order.id).label("cnt"),
        )
        .outerjoin(
            Invoice,
            (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.RECEIVABLE),
        )
        .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
        .group_by(month_col)
        .subquery()
    )
    pay_agg = (
        db.query(
            month_col.label("month"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("pay"),
        )
        .outerjoin(
            Invoice,
            (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.PAYABLE),
        )
        .filter(Order.created_at >= start_dt, Order.created_at < end_dt)
        .group_by(month_col)
        .subquery()
    )

    combined = (
        db.query(
            recv_agg.c.month,
            func.coalesce(recv_agg.c.recv, 0).label("recv"),
            func.coalesce(pay_agg.c.pay, 0).label("pay"),
            recv_agg.c.cnt,
        )
        .outerjoin(pay_agg, recv_agg.c.month == pay_agg.c.month)
        .order_by(recv_agg.c.month.asc())
        .all()
    )

    items: List[dict] = []
    for row in combined:
        month_str = row.month.strftime("%Y-%m") if hasattr(row.month, "strftime") else str(row.month)[:7]
        profit = row.recv - row.pay
        margin = (profit / row.recv * 100) if row.recv > 0 else 0
        items.append({
            "month": month_str,
            "order_count": row.cnt,
            "receivable": round(row.recv, 2),
            "payable": round(row.pay, 2),
            "profit": round(profit, 2),
            "margin_pct": round(margin, 2),
        })

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "items": items,
    }


# ─── 订单状态分析 ─────────────────────────────────────────────

# 订单状态中文映射
_ORDER_STATUS_CN = {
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
    "completed": "已完成",
    "cancelled": "已取消",
}

# 状态流转顺序（用于计算阶段耗时）
_STATUS_FLOW = [
    "pending", "booking", "booked", "pickup_scheduled",
    "customs_declared", "loaded", "in_transit", "arrived",
    "customs_cleared", "delivering", "completed",
]


def generate_order_status_report(
    db: Session,
    start_date: date,
    end_date: date,
    transport_mode: Optional[str] = None,
) -> dict:
    """订单状态分析报表。

    统计维度：
    1. 各状态订单数量分布（含百分比）
    2. 各阶段平均处理时长（天）
    3. 瓶颈识别：停留时间最长的状态
    4. 按运输方式分类统计
    """
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

    mode_filter = []
    if transport_mode:
        from ..models.order import TransportMode
        try:
            mode_filter.append(Order.transport_mode == TransportMode[transport_mode.upper()])
        except KeyError:
            pass

    base_query = db.query(Order).filter(
        Order.created_at >= start_dt,
        Order.created_at < end_dt,
        *mode_filter,
    )

    total_orders = base_query.count()
    if total_orders == 0:
        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_orders": 0,
            "status_distribution": [],
            "stage_durations": [],
            "bottleneck_status": None,
            "transport_mode_breakdown": {},
        }

    # ── 1. 各状态订单数量分布 ──
    status_counts = (
        db.query(Order.status, func.count(Order.id).label("cnt"))
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            *mode_filter,
        )
        .group_by(Order.status)
        .all()
    )

    status_distribution = []
    for row in status_counts:
        status_val = row.status.value if hasattr(row.status, 'value') else str(row.status)
        cnt = row.cnt
        pct = round(cnt / total_orders * 100, 2) if total_orders > 0 else 0
        status_distribution.append({
            "status": status_val,
            "status_cn": _ORDER_STATUS_CN.get(status_val, status_val),
            "count": cnt,
            "percentage": pct,
        })
    # Sort by flow order for readability
    status_distribution.sort(
        key=lambda x: _STATUS_FLOW.index(x["status"]) if x["status"] in _STATUS_FLOW else 99
    )

    # ── 2. 各阶段平均处理时长 ──
    # Fetch orders with relevant timestamps for duration calculation
    orders = base_query.all()
    stage_durations: dict[str, list[float]] = {}

    for order in orders:
        created = order.created_at or datetime.min
        
        # pending → booking: time from creation to booking_no set
        if order.booking_no:
            # Approximate: use updated_at as proxy for when status changed
            # Better: use actual timestamps from order fields
            pass
        
        # Calculate stage durations using available timestamps
        # pickup_date → etd (waiting for departure)
        if order.pickup_date and order.etd:
            wait_days = (order.etd.date() - order.pickup_date).days
            if "pending_to_departure" not in stage_durations:
                stage_durations["pending_to_departure"] = []
            stage_durations["pending_to_departure"].append(wait_days)
        
        # etd → eta (transit time expected)
        if order.etd and order.eta:
            transit_days = (order.eta - order.etd).total_seconds() / 86400
            if "expected_transit" not in stage_durations:
                stage_durations["expected_transit"] = []
            stage_durations["expected_transit"].append(transit_days)
        
        # actual_departure → actual_arrival (actual transit)
        if order.actual_departure and order.actual_arrival:
            actual_transit = (order.actual_arrival - order.actual_departure).total_seconds() / 86400
            if "actual_transit" not in stage_durations:
                stage_durations["actual_transit"] = []
            stage_durations["actual_transit"].append(actual_transit)
        
        # created → completed (total cycle time for completed orders)
        if order.status and (order.status.value if hasattr(order.status, 'value') else str(order.status)) == "completed":
            if order.updated_at:
                total_days = (order.updated_at - created).total_seconds() / 86400
                if "total_cycle" not in stage_durations:
                    stage_durations["total_cycle"] = []
                stage_durations["total_cycle"].append(total_days)

    # Also calculate status停留时间 from shipment milestones
    shipments = db.query(Shipment).join(Order, Shipment.order_id == Order.id).filter(
        Order.created_at >= start_dt,
        Order.created_at < end_dt,
        *mode_filter,
    ).all()
    
    milestone_durations: dict[str, list[float]] = {}
    for ship in shipments:
        milestones = [
            ("booking_to_cutoff", ship.booking_confirmed_at, ship.cut_off_at),
            ("cutoff_to_loaded", ship.cut_off_at, ship.loaded_at),
            ("loaded_to_departed", ship.loaded_at, ship.departed_at),
            ("departed_to_arrived", ship.departed_at, ship.arrived_at),
            ("arrived_to_unloaded", ship.arrived_at, ship.unloaded_at),
        ]
        for key, start_time, end_time in milestones:
            if start_time and end_time:
                days = (end_time - start_time).total_seconds() / 86400
                if key not in milestone_durations:
                    milestone_durations[key] = []
                milestone_durations[key].append(days)

    stage_cn_map = {
        "pending_to_departure": "接单到离港",
        "expected_transit": "预计航程",
        "actual_transit": "实际航程",
        "total_cycle": "订单总周期(天)",
        "booking_to_cutoff": "订舱到截关",
        "cutoff_to_loaded": "截关到装船",
        "loaded_to_departed": "装船到离港",
        "departed_to_arrived": "离港到到港",
        "arrived_to_unloaded": "到港到卸船",
    }

    stage_durations_list = []
    all_stages = {**stage_durations, **milestone_durations}
    for stage_key, durations in all_stages.items():
        if not durations:
            continue
        avg_days = round(sum(durations) / len(durations), 2)
        min_days = round(min(durations), 2)
        max_days = round(max(durations), 2)
        stage_durations_list.append({
            "stage": stage_key,
            "stage_cn": stage_cn_map.get(stage_key, stage_key),
            "avg_days": avg_days,
            "min_days": min_days,
            "max_days": max_days,
            "sample_count": len(durations),
        })

    # ── 3. 瓶颈识别：停留时间最长的阶段 ──
    bottleneck = None
    if stage_durations_list:
        bottleneck = max(stage_durations_list, key=lambda x: x["avg_days"])

    # ── 4. 按运输方式分类统计 ──
    transport_breakdown = (
        db.query(
            Order.transport_mode,
            func.count(Order.id).label("cnt"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
        )
        .group_by(Order.transport_mode)
        .all()
    )

    transport_mode_breakdown = {}
    for row in transport_breakdown:
        mode_val = row.transport_mode.value if hasattr(row.transport_mode, 'value') else str(row.transport_mode)
        transport_mode_breakdown[mode_val] = {
            "count": row.cnt,
            "percentage": round(row.cnt / total_orders * 100, 2) if total_orders > 0 else 0,
        }

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_orders": total_orders,
        "status_distribution": status_distribution,
        "stage_durations": stage_durations_list,
        "bottleneck_status": bottleneck,
        "transport_mode_breakdown": transport_mode_breakdown,
    }


# ─── 操作员绩效报告 ─────────────────────────────────────────────

_OPERATOR_ROLE_CN = {
    "sales": "销售",
    "operator": "操作",
    "finance": "财务",
    "admin": "管理员",
}


def generate_operator_performance_report(
    db: Session,
    start_date: date,
    end_date: date,
    role_filter: Optional[str] = None,
    department: Optional[str] = None,
) -> dict:
    """操作员绩效报告。

    统计维度：
    1. 按销售人员：订单数、收入、平均处理时长
    2. 按操作人员：订单数、完成率、平均处理时长
    3. 综合排名与效率分析
    """
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time()) + timedelta(days=1)

    # ── 销售人员绩效 ──
    sales_filter = []
    if role_filter and role_filter == "sales":
        pass  # Only show sales people
    if department:
        sales_filter.append(User.department == department)

    # Sales performance: orders handled + revenue generated
    recv_agg = (
        db.query(
            Invoice.customer_id.label("cid"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("recv"),
        )
        .filter(
            Invoice.invoice_type == InvoiceType.RECEIVABLE,
            Invoice.invoice_date >= start_date,
            Invoice.invoice_date <= end_date,
        )
        .group_by(Invoice.customer_id)
        .subquery()
    )

    # Get all orders with sales_person info
    order_with_sales = (
        db.query(
            Order.sales_person_id,
            func.count(Order.id).label("order_count"),
            func.sum(Order.container_count).label("total_containers"),
            func.coalesce(func.sum(Order.total_weight), 0).label("total_weight"),
            func.coalesce(func.sum(Order.total_volume), 0).label("total_volume"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.sales_person_id != None,
        )
        .group_by(Order.sales_person_id)
        .all()
    )

    # Completed orders per sales person
    completed_agg = (
        db.query(
            Order.sales_person_id,
            func.count(Order.id).label("completed_count"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.status == OrderStatus.COMPLETED,
            Order.sales_person_id != None,
        )
        .group_by(Order.sales_person_id)
        .all()
    )
    completed_map = {row.sales_person_id: row.completed_count for row in completed_agg}

    # Revenue per customer mapped to sales person via shipper
    revenue_by_sales: dict[int, float] = {}
    orders_for_revenue = (
        db.query(Order.shipper_id, Order.sales_person_id)
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.sales_person_id != None,
        )
        .all()
    )
    shipper_to_sales = {}
    for o in orders_for_revenue:
        shipper_to_sales[o.shipper_id] = o.sales_person_id

    recv_rows = db.query(recv_agg).all()
    for row in recv_rows:
        sales_id = shipper_to_sales.get(row.cid)
        if sales_id:
            revenue_by_sales[sales_id] = revenue_by_sales.get(sales_id, 0) + row.recv

    # Get user info for each sales person
    all_sales_ids = set()
    for row in order_with_sales:
        if row.sales_person_id:
            all_sales_ids.add(row.sales_person_id)

    users_map = {}
    if all_sales_ids:
        users_list = db.query(User).filter(User.id.in_(all_sales_ids)).all()
        users_map = {u.id: u for u in users_list}

    sales_performance = []
    for row in order_with_sales:
        if not row.sales_person_id:
            continue
        user = users_map.get(row.sales_person_id)
        if role_filter == "sales" and user and (user.role.value if hasattr(user.role, 'value') else str(user.role)) != "sales":
            continue
        if department and user and user.department != department:
            continue

        order_count = row.order_count
        completed_count = completed_map.get(row.sales_person_id, 0)
        completion_rate = round(completed_count / order_count * 100, 2) if order_count > 0 else 0
        revenue = revenue_by_sales.get(row.sales_person_id, 0)
        avg_revenue = round(revenue / order_count, 2) if order_count > 0 else 0

        sales_performance.append({
            "user_id": row.sales_person_id,
            "name": user.full_name or user.username if user else "未知",
            "role": user.role.value if user and hasattr(user.role, 'value') else str(user.role) if user else "",
            "department": user.department or "",
            "order_count": order_count,
            "completed_count": completed_count,
            "completion_rate": completion_rate,
            "total_containers": int(row.total_containers or 0),
            "total_weight": round(row.total_weight or 0, 2),
            "total_volume": round(row.total_volume or 0, 2),
            "revenue": round(revenue, 2),
            "avg_revenue_per_order": avg_revenue,
        })

    # Sort by revenue descending
    sales_performance.sort(key=lambda x: x["revenue"], reverse=True)

    # ── 操作人员绩效 ──
    operator_orders = (
        db.query(
            Order.operator_id,
            func.count(Order.id).label("order_count"),
            func.sum(Order.container_count).label("total_containers"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.operator_id != None,
        )
        .group_by(Order.operator_id)
        .all()
    )

    operator_completed = (
        db.query(
            Order.operator_id,
            func.count(Order.id).label("completed_count"),
        )
        .filter(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.status == OrderStatus.COMPLETED,
            Order.operator_id != None,
        )
        .group_by(Order.operator_id)
        .all()
    )
    operator_completed_map = {row.operator_id: row.completed_count for row in operator_completed}

    all_operator_ids = set()
    for row in operator_orders:
        if row.operator_id:
            all_operator_ids.add(row.operator_id)

    operator_users_map = {}
    if all_operator_ids:
        operator_users = db.query(User).filter(User.id.in_(all_operator_ids)).all()
        operator_users_map = {u.id: u for u in operator_users}

    operator_performance = []
    for row in operator_orders:
        if not row.operator_id:
            continue
        user = operator_users_map.get(row.operator_id)
        if role_filter == "operator" and user and (user.role.value if hasattr(user.role, 'value') else str(user.role)) != "operator":
            continue
        if department and user and user.department != department:
            continue

        order_count = row.order_count
        completed_count = operator_completed_map.get(row.operator_id, 0)
        completion_rate = round(completed_count / order_count * 100, 2) if order_count > 0 else 0

        operator_performance.append({
            "user_id": row.operator_id,
            "name": user.full_name or user.username if user else "未知",
            "role": user.role.value if user and hasattr(user.role, 'value') else str(user.role) if user else "",
            "department": user.department or "",
            "order_count": order_count,
            "completed_count": completed_count,
            "completion_rate": completion_rate,
            "total_containers": int(row.total_containers or 0),
        })

    operator_performance.sort(key=lambda x: x["order_count"], reverse=True)

    # ── 汇总统计 ──
    total_orders = sum(s["order_count"] for s in sales_performance) + sum(o["order_count"] for o in operator_performance)
    total_revenue = sum(s["revenue"] for s in sales_performance)

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "sales_performance": sales_performance,
        "operator_performance": operator_performance,
        "summary": {
            "total_sales_people": len(sales_performance),
            "total_operators": len(operator_performance),
            "total_orders_tracked": total_orders,
            "total_revenue": round(total_revenue, 2),
        },
    }


# ─── 报表快照保存 ─────────────────────────────────────────────

def save_report_snapshot(
    db: Session,
    report_type: str,
    start_date: date,
    end_date: date,
    data: dict,
    generated_by: Optional[int] = None,
    notes: Optional[str] = None,
) -> int:
    """将报表结果保存到 reports 表，供快速查询。"""
    from ..models.report import Report, ReportType

    report = Report(
        report_type=ReportType(report_type),
        start_date=start_date,
        end_date=end_date,
        data_json=json.dumps(data, ensure_ascii=False),
        summary_json=json.dumps({
            "total_items": len(data.get("items", [])),
            "generated_at": datetime.utcnow().isoformat(),
        }, ensure_ascii=False),
        generated_by=generated_by,
        notes=notes,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report.id


# ─── Excel 导出 ─────────────────────────────────────────────

# 样式常量
_HEADER_FONT = Font(name="Microsoft YaHei", bold=True, size=11, color="FFFFFF")
_HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
_HEADER_ALIGN = Alignment(horizontal="center", vertical="center")
_SUMMARY_FONT = Font(name="Microsoft YaHei", bold=True, size=11)
_SUMMARY_FILL = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
_THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)
_TITLE_FONT = Font(name="Microsoft YaHei", bold=True, size=14)

# 每种报表类型的列定义：(key, 中文标题, 宽度)
_REPORT_COLUMNS = {
    "customer_revenue": [
        ("customer_id", "客户ID", 10),
        ("customer_name", "客户名称", 25),
        ("order_count", "订单数", 10),
        ("total_receivable", "应收总额(USD)", 18),
        ("total_paid", "已收金额", 18),
        ("total_payable", "应付总额(USD)", 18),
        ("profit", "利润", 18),
        ("avg_order_value", "平均订单价值", 18),
    ],
    "route_volume": [
        ("port_of_loading", "装货港", 15),
        ("port_of_discharge", "卸货港", 15),
        ("transport_mode", "运输方式", 12),
        ("order_count", "订单数", 10),
        ("total_containers", "集装箱数", 12),
        ("total_weight", "总重量(kg)", 15),
        ("total_volume", "总体积(CBM)", 15),
        ("total_revenue", "总收入", 18),
        ("avg_transit_days", "平均航程(天)", 15),
    ],
    "profit_analysis": [
        ("dimension_key", "维度标识", 20),
        ("dimension_label", "显示名称", 30),
        ("receivable", "应收", 18),
        ("payable", "应付", 18),
        ("gross_profit", "毛利", 18),
        ("margin_pct", "利润率(%)", 15),
        ("order_count", "订单数", 10),
    ],
    "monthly_summary": [
        ("month", "月份", 12),
        ("order_count", "订单数", 10),
        ("receivable", "应收", 18),
        ("payable", "应付", 18),
        ("profit", "利润", 18),
        ("margin_pct", "利润率(%)", 15),
    ],
    "order_status": [
        ("status_cn", "状态", 18),
        ("count", "订单数", 10),
        ("percentage", "占比(%)", 12),
    ],
    "operator_performance": [
        ("name", "姓名", 15),
        ("role", "角色", 12),
        ("department", "部门", 12),
        ("order_count", "订单数", 10),
        ("completed_count", "完成数", 10),
        ("completion_rate", "完成率(%)", 12),
        ("total_containers", "总箱数", 10),
        ("revenue", "收入", 18),
    ],
}

# 报表中文名称
_REPORT_NAMES = {
    "customer_revenue": "客户收入分析",
    "route_volume": "航线货量分析",
    "profit_analysis": "利润分析",
    "monthly_summary": "月度业务汇总",
    "order_status": "订单状态分析",
    "operator_performance": "操作员绩效报告",
}


def _format_value(val, key: str):
    """格式化单元格值。"""
    if val is None:
        return ""
    # 百分比字段
    if key.endswith("pct") or key == "margin_pct":
        return f"{val:.2f}%"
    # 金额/重量/体积 — 保留2位小数
    if isinstance(val, float):
        return f"{val:.2f}"
    return val


def _build_excel(report_type: str, data: dict) -> io.BytesIO:
    """
    将报表数据构建为 Excel 文件。
    
    返回 BytesIO 对象，包含 .xlsx 内容。
    """
    columns = _REPORT_COLUMNS.get(report_type)
    if not columns:
        raise ValueError(f"不支持的报表类型: {report_type}")

    report_name = _REPORT_NAMES.get(report_type, report_type)

    # 不同报表使用不同的数据键
    _ITEM_KEYS = {
        "customer_revenue": "items",
        "route_volume": "items",
        "profit_analysis": "items",
        "monthly_summary": "items",
        "order_status": "status_distribution",
        "operator_performance": "sales_performance",
    }
    items = data.get(_ITEM_KEYS.get(report_type, "items"), [])
    large_dataset = len(items) > 10000

    # 汇总信息构建（两种模式共用）
    summary_keys = [k for k in data.keys() if k not in ("items", "start_date", "end_date", "dimension")]
    summary_labels = {
        "total_customers": "客户总数",
        "total_routes": "航线总数",
        "total_orders": "订单总数",
        "total_receivable": "应收总额",
        "total_payable": "应付总额",
        "total_profit": "利润总计",
        "avg_margin_pct": "平均利润率",
    }
    summary_parts = []
    for sk in summary_keys:
        label = summary_labels.get(sk, sk)
        val = data[sk]
        if isinstance(val, float):
            summary_parts.append(f"{label}: {val:.2f}")
        else:
            summary_parts.append(f"{label}: {val}")

    from openpyxl.utils import get_column_letter

    if large_dataset:
        # ── write_only 模式：大数据量优化 ──
        wb = Workbook(write_only=True)
        ws = wb.create_sheet()

        # 标题行
        ws.append([report_name] + [None] * (len(columns) - 1))
        # 汇总信息行
        if summary_parts:
            ws.append([", ".join(summary_parts)] + [None] * (len(columns) - 1))
        else:
            ws.append([f"统计期间: {data.get('start_date', '')} ~ {data.get('end_date', '')}"] + [None] * (len(columns) - 1))
        # 列头
        header_row = [col[1] for col in columns]
        ws.append(header_row)

        # 数据行
        for item in items:
            row = []
            for key, _label, _width in columns:
                val = item.get(key)
                row.append(_format_value(val, key))
            ws.append(row)

    else:
        # ── 普通模式：支持样式、合并单元格、筛选 ──
        wb = Workbook()
        ws = wb.active
        ws.title = report_name

        # 标题
        ws.append([report_name, f"统计期间: {data.get('start_date', '')} ~ {data.get('end_date', '')}"])
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(columns))
        for cell in ws[1]:
            cell.font = _TITLE_FONT
            cell.alignment = Alignment(horizontal="left", vertical="center")

        # 空行
        ws.append([None] * len(columns))

        # 汇总信息
        header_row_num = 3  # 列头默认在第3行（无汇总信息时）
        if summary_parts:
            ws.append([", ".join(summary_parts)] + [None] * (len(columns) - 1))
            for cell in ws[3]:
                cell.font = _SUMMARY_FONT
                cell.fill = _SUMMARY_FILL
            # 空行
            ws.append([None] * len(columns))
            header_row_num = 5  # 有汇总信息时列头在第5行

        # 列头
        header_row = [col[1] for col in columns]
        ws.append(header_row)
        for cell in ws[header_row_num]:
            cell.font = _HEADER_FONT
            cell.fill = _HEADER_FILL
            cell.alignment = _HEADER_ALIGN
            cell.border = _THIN_BORDER

        # 数据行
        for item in items:
            row = []
            for key, _label, _width in columns:
                val = item.get(key)
                row.append(_format_value(val, key))
            ws.append(row)

        # 列宽
        for col_idx, (_key, _label, width) in enumerate(columns, 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = width

        # 数据行边框 + 居中对齐（从列头行开始到最后一行）
        for row in ws.iter_rows(min_row=header_row_num, max_row=ws.max_row,
                                 min_col=1, max_col=len(columns)):
            for cell in row:
                cell.border = _THIN_BORDER
                cell.alignment = Alignment(horizontal="center", vertical="center")

        # 冻结列头（冻结在列头之上）
        ws.freeze_panes = f"A{header_row_num + 1}"

        # 自动筛选
        last_col = get_column_letter(len(columns))
        ws.auto_filter.ref = f"A{header_row_num}:{last_col}{ws.max_row}"

    # 写入内存
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def export_report_to_excel(
    report_type: str,
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    **kwargs,
) -> io.BytesIO:
    """
    统一报表导出入口。
    
    根据 report_type 调用对应服务函数获取数据，再生成 Excel。
    
    Args:
        report_type: 报表类型 (customer_revenue | route_volume | profit_analysis | monthly_summary)
        db: 数据库会话
        start_date: 起始日期（默认最近3个月）
        end_date: 截止日期（默认今天）
        **kwargs: 传递给对应服务函数的额外参数
    
    Returns:
        io.BytesIO: Excel 文件内容
    """
    from datetime import timedelta
    
    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = end_date - timedelta(days=90)

    # 根据类型调用对应服务函数
    if report_type == "customer_revenue":
        data = generate_customer_revenue_report(
            db,
            start_date=start_date,
            end_date=end_date,
            min_order_count=kwargs.get("min_order_count", 0),
            sort_by=kwargs.get("sort_by", "revenue"),
            limit=kwargs.get("limit", 200),
        )
    elif report_type == "route_volume":
        data = generate_route_volume_report(
            db,
            start_date=start_date,
            end_date=end_date,
            transport_mode=kwargs.get("transport_mode"),
            sort_by=kwargs.get("sort_by", "volume"),
            limit=kwargs.get("limit", 200),
        )
    elif report_type == "profit_analysis":
        data = generate_profit_report(
            db,
            start_date=start_date,
            end_date=end_date,
            dimension=kwargs.get("dimension", "customer"),
            currency=kwargs.get("currency"),
        )
    elif report_type == "monthly_summary":
        data = generate_monthly_summary(
            db,
            start_date=start_date,
            end_date=end_date,
        )
    elif report_type == "order_status":
        data = generate_order_status_report(
            db,
            start_date=start_date,
            end_date=end_date,
            transport_mode=kwargs.get("transport_mode"),
        )
    elif report_type == "operator_performance":
        data = generate_operator_performance_report(
            db,
            start_date=start_date,
            end_date=end_date,
            role_filter=kwargs.get("role_filter"),
            department=kwargs.get("department"),
        )
    else:
        raise ValueError(f"不支持的报表类型: {report_type}。支持: customer_revenue, route_volume, profit_analysis, monthly_summary, order_status, operator_performance")

    return _build_excel(report_type, data)
