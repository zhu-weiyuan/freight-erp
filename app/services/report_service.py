"""数据分析报表服务层。"""
import json
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.customer import Customer
from ..models.order import Order, OrderStatus
from ..models.invoice import Invoice, InvoiceType, InvoiceLine
from ..models.shipment import Shipment


def _date_filter(start: date, end: date):
    """返回日期过滤条件字符串模板。"""
    return start, end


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

    # 每个客户的订单数 + 应收总额 + 已收金额 + 应付总额（成本）
    subquery = (
        db.query(
            Order.shipper_id.label("customer_id"),
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(
                Invoice.total_amount
            ), 0).label("total_receivable"),
            func.coalesce(func.sum(
                Invoice.paid_amount
            ), 0).label("total_paid"),
        )
        .outerjoin(
            Invoice,
            (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.RECEIVABLE),
        )
        .filter(
            Order.created_at >= datetime.combine(start_date, datetime.min.time()),
            Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
        )
        .group_by(Order.shipper_id)
        .subquery()
    )

    # 应付（成本）部分 — payable invoices linked to same orders
    cost_sub = (
        db.query(
            Order.shipper_id.label("customer_id"),
            func.coalesce(func.sum(Invoice.total_amount), 0).label("total_payable"),
        )
        .outerjoin(
            Invoice,
            (Invoice.order_id == Order.id) & (Invoice.invoice_type == InvoiceType.PAYABLE),
        )
        .filter(
            Order.created_at >= datetime.combine(start_date, datetime.min.time()),
            Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
        )
        .group_by(Order.shipper_id)
        .subquery()
    )

    from sqlalchemy import select as sa_select
    # Build combined query
    customers = db.query(Customer).all()
    items: List[dict] = []

    for customer in customers:
        order_count = (
            db.query(func.count(Order.id))
            .filter(
                Order.shipper_id == customer.id,
                Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
            )
            .scalar() or 0
        )
        if order_count < min_order_count:
            continue

        total_receivable = (
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(
                Invoice.customer_id == customer.id,
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
                Invoice.invoice_date >= start_date,
                Invoice.invoice_date <= end_date,
            )
            .scalar() or 0
        )

        total_paid = (
            db.query(func.coalesce(func.sum(Invoice.paid_amount), 0))
            .filter(
                Invoice.customer_id == customer.id,
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
                Invoice.invoice_date >= start_date,
                Invoice.invoice_date <= end_date,
            )
            .scalar() or 0
        )

        total_payable = (
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(
                Invoice.customer_id == customer.id,
                Invoice.invoice_type == InvoiceType.PAYABLE,
                Invoice.invoice_date >= start_date,
                Invoice.invoice_date <= end_date,
            )
            .scalar() or 0
        )

        profit = total_receivable - total_payable
        avg_order_value = total_receivable / order_count if order_count > 0 else 0

        items.append({
            "customer_id": customer.id,
            "customer_name": customer.name,
            "order_count": order_count,
            "total_receivable": round(total_receivable, 2),
            "total_paid": round(total_paid, 2),
            "total_payable": round(total_payable, 2),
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
        Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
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

    items: List[dict] = []
    total_orders = 0

    for row in routes:
        route_key = f"{row.port_of_loading}/{row.port_of_discharge}"

        # Revenue for this route
        route_orders = (
            db.query(Order.id)
            .filter(
                Order.port_of_loading == row.port_of_loading,
                Order.port_of_discharge == row.port_of_discharge,
                *date_filter,
                *mode_filter,
            )
            .all()
        )
        order_ids = [o.id for o in route_orders]

        total_revenue = (
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(
                Invoice.order_id.in_(order_ids) if order_ids else False,
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
            )
            .scalar() or 0
        )

        # Avg transit days from shipments
        avg_transit = None
        if order_ids:
            shipments = (
                db.query(Shipment)
                .filter(
                    Shipment.order_id.in_(order_ids),
                    Shipment.departed_at != None,
                    Shipment.arrived_at != None,
                )
                .all()
            )
            if shipments:
                days = []
                for s in shipments:
                    delta = s.arrived_at - s.departed_at
                    days.append(delta.total_seconds() / 86400)
                avg_transit = round(sum(days) / len(days), 1)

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
        customers = db.query(Customer).all()
        for c in customers:
            recv = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.customer_id == c.id,
                    Invoice.invoice_type == InvoiceType.RECEIVABLE,
                    Invoice.invoice_date >= start_date,
                    Invoice.invoice_date <= end_date,
                )
                .scalar() or 0
            )
            pay = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.customer_id == c.id,
                    Invoice.invoice_type == InvoiceType.PAYABLE,
                    Invoice.invoice_date >= start_date,
                    Invoice.invoice_date <= end_date,
                )
                .scalar() or 0
            )
            order_count = (
                db.query(func.count(Order.id))
                .filter(
                    Order.shipper_id == c.id,
                    Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                    Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
                )
                .scalar() or 0
            )
            if recv == 0 and pay == 0:
                continue
            profit = recv - pay
            margin = (profit / recv * 100) if recv > 0 else 0
            grand_receivable += recv
            grand_payable += pay
            items.append({
                "dimension_key": str(c.id),
                "dimension_label": c.name,
                "receivable": round(recv, 2),
                "payable": round(pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": order_count,
            })

    elif dimension == "route":
        routes = (
            db.query(Order.port_of_loading, Order.port_of_discharge)
            .filter(
                Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
            )
            .distinct()
            .all()
        )
        for row in routes:
            route_orders = (
                db.query(Order.id)
                .filter(
                    Order.port_of_loading == row.port_of_loading,
                    Order.port_of_discharge == row.port_of_discharge,
                    Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                    Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
                )
                .all()
            )
            order_ids = [o.id for o in route_orders]
            if not order_ids:
                continue

            recv = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id.in_(order_ids),
                    Invoice.invoice_type == InvoiceType.RECEIVABLE,
                )
                .scalar() or 0
            )
            pay = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id.in_(order_ids),
                    Invoice.invoice_type == InvoiceType.PAYABLE,
                )
                .scalar() or 0
            )
            profit = recv - pay
            margin = (profit / recv * 100) if recv > 0 else 0
            grand_receivable += recv
            grand_payable += pay
            items.append({
                "dimension_key": f"{row.port_of_loading}/{row.port_of_discharge}",
                "dimension_label": f"{row.port_of_loading} → {row.port_of_discharge}",
                "receivable": round(recv, 2),
                "payable": round(pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": len(order_ids),
            })

    elif dimension == "monthly":
        # Group by month
        months = set()
        orders_in_range = (
            db.query(Order)
            .filter(
                Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
            )
            .all()
        )
        for o in orders_in_range:
            months.add(o.created_at.strftime("%Y-%m"))

        for month_str in sorted(months):
            month_start = datetime.strptime(month_str, "%Y-%m").replace(day=1)
            # next month
            y, m = map(int, month_str.split("-"))
            if m == 12:
                next_month_start = datetime(y + 1, 1, 1)
            else:
                next_month_start = datetime(y, m + 1, 1)

            order_ids = [
                o.id for o in orders_in_range
                if o.created_at >= month_start and o.created_at < next_month_start
            ]
            if not order_ids:
                continue

            recv = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id.in_(order_ids),
                    Invoice.invoice_type == InvoiceType.RECEIVABLE,
                )
                .scalar() or 0
            )
            pay = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id.in_(order_ids),
                    Invoice.invoice_type == InvoiceType.PAYABLE,
                )
                .scalar() or 0
            )
            profit = recv - pay
            margin = (profit / recv * 100) if recv > 0 else 0
            grand_receivable += recv
            grand_payable += pay
            items.append({
                "dimension_key": month_str,
                "dimension_label": month_str,
                "receivable": round(recv, 2),
                "payable": round(pay, 2),
                "gross_profit": round(profit, 2),
                "margin_pct": round(margin, 2),
                "order_count": len(order_ids),
            })

    elif dimension == "order":
        orders_in_range = (
            db.query(Order)
            .filter(
                Order.created_at >= datetime.combine(start_date, datetime.min.time()),
                Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
            )
            .all()
        )
        for o in orders_in_range:
            recv = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id == o.id,
                    Invoice.invoice_type == InvoiceType.RECEIVABLE,
                )
                .scalar() or 0
            )
            pay = (
                db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
                .filter(
                    Invoice.order_id == o.id,
                    Invoice.invoice_type == InvoiceType.PAYABLE,
                )
                .scalar() or 0
            )
            profit = recv - pay
            margin = (profit / recv * 100) if recv > 0 else 0
            grand_receivable += recv
            grand_payable += pay
            items.append({
                "dimension_key": o.order_no,
                "dimension_label": o.order_no,
                "receivable": round(recv, 2),
                "payable": round(pay, 2),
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

    orders_in_range = (
        db.query(Order)
        .filter(
            Order.created_at >= datetime.combine(start_date, datetime.min.time()),
            Order.created_at < datetime.combine(end_date, datetime.max.time()) + __import__('datetime').timedelta(days=1),
        )
        .all()
    )

    # Group by month
    monthly_data: dict[str, dict] = {}
    for o in orders_in_range:
        key = o.created_at.strftime("%Y-%m")
        if key not in monthly_data:
            monthly_data[key] = {"order_ids": [], "count": 0}
        monthly_data[key]["order_ids"].append(o.id)
        monthly_data[key]["count"] += 1

    items: List[dict] = []
    for month_str in sorted(monthly_data.keys()):
        data = monthly_data[month_str]
        order_ids = data["order_ids"]

        recv = (
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(
                Invoice.order_id.in_(order_ids),
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
            )
            .scalar() or 0
        )
        pay = (
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(
                Invoice.order_id.in_(order_ids),
                Invoice.invoice_type == InvoiceType.PAYABLE,
            )
            .scalar() or 0
        )
        profit = recv - pay
        margin = (profit / recv * 100) if recv > 0 else 0

        items.append({
            "month": month_str,
            "order_count": data["count"],
            "receivable": round(recv, 2),
            "payable": round(pay, 2),
            "profit": round(profit, 2),
            "margin_pct": round(margin, 2),
        })

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "items": items,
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
