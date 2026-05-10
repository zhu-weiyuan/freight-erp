"""Celery 异步任务。

Celery is lazily initialized so the module can be imported in test environments
where Celery (and Redis) are not installed.  Call `ensure_celery()` to get the
app instance; the task functions work regardless.
"""
from datetime import datetime
import os
from typing import Optional

celery_app: Optional[object] = None


def _lazy_celery():
    """Return a Celery app, creating it on first call."""
    global celery_app
    if celery_app is not None:
        return celery_app
    try:
        from celery import Celery as _Celery
    except ImportError:
        raise ImportError(
            "Celery is not installed. Install it with: pip install celery[redis]"
        )

    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    celery_app = _Celery("freightflow", broker=redis_url, backend=redis_url)
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Shanghai",
        enable_utc=True,
        beat_schedule={
            "check-overdue-invoices": {
                "task": "app.tasks.check_overdue_invoices",
                "schedule": 86400,  # Every 24h
            },
            "check-upcoming-cutoffs": {
                "task": "app.tasks.check_upcoming_cutoffs",
                "schedule": 21600,  # Every 6h
            },
            "check-ship-schedule-warnings": {
                "task": "app.tasks.check_ship_schedule_warnings",
                "schedule": 21600,  # Every 6h
            },
            "check-credit-limit-warnings": {
                "task": "app.tasks.check_credit_limit_warnings",
                "schedule": 43200,  # Every 12h
            },
            "sync-exchange-rates": {
                "task": "app.tasks.sync_exchange_rates",
                "schedule": 43200,  # Every 12h
            },
            "check-stale-orders": {
                "task": "app.tasks.check_stale_orders",
                "schedule": 86400,  # Every 24h
            },
        },
    )
    return celery_app


def ensure_celery():
    """Public helper to get (or create) the Celery app."""
    return _lazy_celery()


# ── Task functions (work with or without Celery) ───────────────

def _check_overdue_invoices_impl():
    """Core logic — decoupled from Celery so it can be called directly."""
    from app.database import SessionLocal
    from app.services.invoice_service import InvoiceService

    db = SessionLocal()
    try:
        service = InvoiceService(db)
        count = service.check_overdue()
        print(f"[task] Updated {count} overdue invoices")
        return count
    finally:
        db.close()


def _check_upcoming_cutoffs_impl(hours: int = 48) -> list[dict]:
    """Core logic — check vessel schedules with upcoming cut-off times.
    
    Returns list of cutoff info dicts for notification purposes.
    """
    from datetime import timedelta
    from app.database import SessionLocal
    from app.models.shipment import VesselSchedule
    from app.models.order import Order
    from app.core.tenant import tenant_aware_query

    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() + timedelta(hours=hours)
        schedules = (
            db.query(VesselSchedule)
            .filter(
                VesselSchedule.status == "active",
                VesselSchedule.cut_off_date != None,
                VesselSchedule.cut_off_date <= cutoff,
                VesselSchedule.cut_off_date >= datetime.utcnow(),
            )
            .order_by(VesselSchedule.cut_off_date.asc())
            .all()
        )
        results = []
        for s in schedules:
            hours_left = (s.cut_off_date - datetime.utcnow()).total_seconds() / 3600
            # Find affected orders
            affected_orders = (
                db.query(Order)
                .filter(
                    Order.port_of_loading == s.port_of_loading,
                    Order.port_of_discharge == s.port_of_discharge,
                    Order.status.in_(["pending", "booking", "booked", "pickup_scheduled"]),
                )
                .all()
            )
            results.append({
                "schedule_id": s.id,
                "carrier": s.carrier,
                "vessel_name": s.vessel_name,
                "voyage_no": s.voyage_no,
                "route": f"{s.port_of_loading}/{s.port_of_discharge}",
                "cutoff_time": s.cut_off_date.isoformat(),
                "hours_left": round(hours_left, 1),
                "affected_order_count": len(affected_orders),
                "affected_orders": [o.order_no for o in affected_orders],
            })
            # Push WebSocket + persistent notifications for each affected order
            schedule_label = f"{s.vessel_name}/{s.voyage_no}"
            try:
                from app.core.notification_bridge import notify_cutoff_warning_bridged
                for o in affected_orders:
                    notify_cutoff_warning_bridged(
                        o.order_no, s.cut_off_date.isoformat(),
                        schedule_label, o.sales_person_id, o.tenant_id
                    )
            except Exception:
                pass  # Best-effort
        print(f"[task] {len(results)} upcoming cut-offs in {hours}h")
        return results
    finally:
        db.close()


def _check_ship_schedule_warnings_impl(hours: int = 72) -> list[dict]:
    """Core logic — check orders with approaching ETD (Estimated Time of Departure).
    
    Returns list of warning info dicts for notification purposes.
    """
    from datetime import timedelta
    from app.database import SessionLocal
    from app.models.order import Order, OrderStatus
    from app.core.tenant import tenant_aware_query

    db = SessionLocal()
    try:
        deadline = datetime.utcnow() + timedelta(hours=hours)
        # Find orders with ETD within the warning window that haven't departed yet
        orders = (
            db.query(Order)
            .filter(
                Order.etd != None,
                Order.actual_departure == None,  # Not yet departed
                Order.status.in_([OrderStatus.BOOKED, OrderStatus.PICKUP_SCHEDULED, 
                                  OrderStatus.CUSTOMS_DECLARED]),
                Order.etd <= deadline,
                Order.etd >= datetime.utcnow(),
            )
            .order_by(Order.etd.asc())
            .all()
        )
        results = []
        for o in orders:
            hours_left = (o.etd - datetime.utcnow()).total_seconds() / 3600
            results.append({
                "order_id": o.id,
                "order_no": o.order_no,
                "status": o.status.value if o.status else None,
                "etd": o.etd.isoformat(),
                "hours_left": round(hours_left, 1),
                "route": f"{o.port_of_loading}/{o.port_of_discharge}",
                "sales_person_id": o.sales_person_id,
            })
            # Push WebSocket + persistent notification for each warning
            try:
                from app.core.notification_bridge import notify_ship_schedule_warning_bridged
                notify_ship_schedule_warning_bridged(
                    o.order_no, o.etd.isoformat(), int(hours_left),
                    o.sales_person_id, o.tenant_id
                )
            except Exception:
                pass  # Best-effort
        print(f"[task] {len(results)} orders with ETD within {hours}h")
        return results
    finally:
        db.close()


def _check_credit_limit_warnings_impl() -> list[dict]:
    """Core logic — check customers approaching credit limit thresholds."""
    from app.database import SessionLocal
    from app.models.credit_limit import CreditLimit, CreditStatus
    from app.models.customer import Customer
    from app.core.tenant import tenant_aware_query

    db = SessionLocal()
    try:
        # Find customers at warning or exceeded status
        warnings = (
            db.query(CreditLimit)
            .filter(
                CreditLimit.status.in_([CreditStatus.WARNING, CreditStatus.EXCEEDED]),
                CreditLimit.is_enforced == 1,
            )
            .all()
        )
        results = []
        for cl in warnings:
            customer = db.query(Customer).filter(Customer.id == cl.customer_id).first()
            if customer:
                usage_pct = (cl.current_usage / cl.credit_limit * 100) if cl.credit_limit > 0 else 0
                results.append({
                    "customer_id": customer.id,
                    "customer_name": customer.name,
                    "credit_limit": cl.credit_limit,
                    "current_usage": cl.current_usage,
                    "usage_pct": round(usage_pct, 1),
                    "status": cl.status.value if cl.status else None,
                    "currency": cl.currency,
                })
                # Push WebSocket + persistent notification
                try:
                    from app.core.notification_bridge import notify_credit_warning_bridged
                    notify_credit_warning_bridged(
                        customer.name, usage_pct, cl.credit_limit, cl.currency,
                        None, customer.tenant_id
                    )
                except Exception:
                    pass  # Best-effort
        print(f"[task] {len(results)} credit limit warnings")
        return results
    finally:
        db.close()


def _check_stale_orders_impl() -> list[dict]:
    """Core logic — check orders stuck in intermediate statuses for too long.

    Detects orders that have been in the same status beyond configured thresholds,
    helping operations teams identify bottleneck orders that need attention.

    Thresholds (configurable via environment variables):
        - BOOKING_STALE_DAYS: 7 days (订舱中超过7天)
        - BOOKED_STALE_DAYS: 14 days (已订舱超过14天)
        - IN_TRANSIT_STALE_DAYS: 30 days (运输中超过30天未更新)
        - DELIVERING_STALE_DAYS: 7 days (派送中超过7天)

    Returns list of stale order info dicts.
    """
    import os
    from datetime import timedelta
    from app.database import SessionLocal
    from app.models.order import Order, OrderStatus

    # Configurable thresholds via environment variables
    thresholds = {
        OrderStatus.BOOKING: int(os.getenv("BOOKING_STALE_DAYS", "7")),
        OrderStatus.BOOKED: int(os.getenv("BOOKED_STALE_DAYS", "14")),
        OrderStatus.IN_TRANSIT: int(os.getenv("IN_TRANSIT_STALE_DAYS", "30")),
        OrderStatus.DELIVERING: int(os.getenv("DELIVERING_STALE_DAYS", "7")),
    }

    db = SessionLocal()
    try:
        results = []
        now = datetime.utcnow()

        for status, threshold_days in thresholds.items():
            stale_since = now - timedelta(days=threshold_days)

            orders = (
                db.query(Order)
                .filter(
                    Order.status == status,
                    Order.updated_at < stale_since,
                )
                .order_by(Order.updated_at.asc())
                .all()
            )

            for o in orders:
                days_in_status = (now - o.updated_at).days
                results.append({
                    "order_id": o.id,
                    "order_no": o.order_no,
                    "status": o.status.value if o.status else None,
                    "days_in_status": days_in_status,
                    "threshold_days": threshold_days,
                    "updated_at": o.updated_at.isoformat() if o.updated_at else None,
                    "sales_person_id": o.sales_person_id,
                    "operator_id": o.operator_id,
                    "tenant_id": o.tenant_id,
                })

                # Push notification to sales person first, then operator as fallback
                target_user_id = o.sales_person_id or o.operator_id
                try:
                    from app.core.notification_bridge import notify_order_stale_status_bridged
                    notify_order_stale_status_bridged(
                        o.order_no,
                        o.status.value if o.status else "unknown",
                        days_in_status,
                        threshold_days,
                        target_user_id,
                        o.tenant_id,
                        ref_id=o.id,
                    )
                except Exception:
                    pass  # Best-effort

        print(f"[task] {len(results)} stale orders detected")
        return results
    finally:
        db.close()


def _generate_report_impl(report_type: str, params: dict = None):
    """Core logic — stub implementation."""
    print(f"[task] Generating {report_type} report with params={params}")
    return {"status": "pending", "type": report_type, "params": params}


# ── Public task entry points ───────────────────────────────────

def check_overdue_invoices():
    """检查逾期发票并更新状态。"""
    return _check_overdue_invoices_impl()


def check_upcoming_cutoffs(hours: int = 48) -> list[dict]:
    """检查即将截关的船期并返回预警信息。"""
    return _check_upcoming_cutoffs_impl(hours)


def check_ship_schedule_warnings(hours: int = 72) -> list[dict]:
    """检查即将到港/离港的订单并发出船期预警。"""
    return _check_ship_schedule_warnings_impl(hours)


def check_credit_limit_warnings() -> list[dict]:
    """检查信用额度预警。"""
    return _check_credit_limit_warnings_impl()


def check_stale_orders() -> list[dict]:
    """检查订单滞留状态预警。

    检测在中间状态停留过长的订单，帮助运营团队识别需要关注的瓶颈订单。
    默认阈值：订舱中>7天、已订舱>14天、运输中>30天、派送中>7天。
    可通过环境变量覆盖：BOOKING_STALE_DAYS, BOOKED_STALE_DAYS, IN_TRANSIT_STALE_DAYS, DELIVERING_STALE_DAYS
    """
    return _check_stale_orders_impl()


def generate_report(report_type: str, params: dict = None):
    """生成报表（月度营收、客户分析等）。"""
    return _generate_report_impl(report_type, params)


def sync_exchange_rates():
    """定时同步汇率 — 从外部 API 获取最新汇率并存储。"""
    from app.database import SessionLocal
    from app.services.exchange_rate_sync import ExchangeRateSyncService

    db = SessionLocal()
    try:
        sync = ExchangeRateSyncService(db)
        result = sync.sync_from_api()
        print(f"[task] Exchange rate sync: {result['synced']} rates from {result['source']}")
        return result
    except Exception as e:
        print(f"[task] Exchange rate sync failed: {e}")
        return {"error": str(e)}
    finally:
        db.close()


# ── Register as Celery tasks if available ───────────────────────
try:
    app = _lazy_celery()
    check_overdue_invoices = app.task(_check_overdue_invoices_impl)
    check_upcoming_cutoffs = app.task(_check_upcoming_cutoffs_impl)
    generate_report = app.task(_generate_report_impl)  # type: ignore
    sync_exchange_rates_task = app.task(sync_exchange_rates)  # type: ignore
except ImportError:
    pass  # Functions above remain plain callables when Celery is absent
