"""Celery 异步任务。"""
import os
from celery import Celery

celery_app = Celery(
    "freightflow",
    broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    beat_schedule={
        # 每天检查逾期发票
        "check-overdue-invoices": {
            "task": "app.tasks.check_overdue_invoices",
            "schedule": 86400,  # every 24h
        },
        # 每6小时检查即将截关的船期
        "check-upcoming-cutoffs": {
            "task": "app.tasks.check_upcoming_cutoffs",
            "schedule": 21600,  # every 6h
        },
    },
)


@celery_app.task
def check_overdue_invoices():
    """检查逾期发票并更新状态。"""
    from app.database import SessionLocal
    from app.services import InvoiceService

    db = SessionLocal()
    try:
        service = InvoiceService(db)
        count = service.check_overdue()
        print(f"[task] Updated {count} overdue invoices")
        return count
    finally:
        db.close()


@celery_app.task
def check_upcoming_cutoffs():
    """检查即将截关的船期并发送通知。"""
    from app.database import SessionLocal
    from app.services import ShipmentService

    db = SessionLocal()
    try:
        service = ShipmentService(db)
        cutoffs = service.get_upcoming_cutoffs(hours=48)
        print(f"[task] {len(cutoffs)} upcoming cut-offs in 48h")
        # TODO: Send WebSocket notifications or emails
        return len(cutoffs)
    finally:
        db.close()


@celery_app.task
def generate_report(report_type: str, params: dict = None):
    """生成报表（月度营收、客户分析等）。"""
    # TODO: Implement report generation
    print(f"[task] Generating {report_type} report with params={params}")
    return {"status": "pending", "type": report_type}
