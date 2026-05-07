"""Celery 异步任务。

Celery is lazily initialized so the module can be imported in test environments
where Celery (and Redis) are not installed.  Call `ensure_celery()` to get the
app instance; the task functions work regardless.
"""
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
                "schedule": 86400,
            },
            "check-upcoming-cutoffs": {
                "task": "app.tasks.check_upcoming_cutoffs",
                "schedule": 21600,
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


def _check_upcoming_cutoffs_impl():
    """Core logic — decoupled from Celery so it can be called directly."""
    from app.database import SessionLocal
    from app.services.shipment_service import ShipmentService

    db = SessionLocal()
    try:
        service = ShipmentService(db)
        cutoffs = service.get_upcoming_cutoffs(hours=48)
        print(f"[task] {len(cutoffs)} upcoming cut-offs in 48h")
        return len(cutoffs)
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


def check_upcoming_cutoffs():
    """检查即将截关的船期并发送通知。"""
    return _check_upcoming_cutoffs_impl()


def generate_report(report_type: str, params: dict = None):
    """生成报表（月度营收、客户分析等）。"""
    return _generate_report_impl(report_type, params)


# ── Register as Celery tasks if available ───────────────────────
try:
    app = _lazy_celery()
    check_overdue_invoices = app.task(_check_overdue_invoices_impl)
    check_upcoming_cutoffs = app.task(_check_upcoming_cutoffs_impl)
    generate_report = app.task(_generate_report_impl)  # type: ignore
except ImportError:
    pass  # Functions above remain plain callables when Celery is absent
