"""通知管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
from ...services.notification_service import NotificationService
from ...schemas.notification import (
    NotificationListResponse,
    NotificationBatchRead,
    NotificationSummary,
)

router = APIRouter()


@router.get("/summary", response_model=NotificationSummary)
def get_notification_summary(
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """获取通知摘要（各类型未读数量）。"""
    service = NotificationService(db)
    return service.get_summary(user.tenant_id)


@router.get("/", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(False),
    type_filter: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """获取通知列表。"""
    service = NotificationService(db)
    return service.list_notifications(
        tenant_id=user.tenant_id,
        user_id=user.id,
        unread_only=unread_only,
        type_filter=type_filter,
        skip=skip,
        limit=limit,
    )


@router.patch("/{notification_id}/read", status_code=200)
def mark_as_read(
    notification_id: int,
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """标记单条通知为已读。"""
    service = NotificationService(db)
    if not service.mark_read(user.tenant_id, notification_id):
        raise HTTPException(404, "Notification not found")
    db.commit()
    return {"message": "Marked as read"}


@router.post("/read-all", status_code=200)
def mark_all_as_read(
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """标记所有通知为已读。"""
    service = NotificationService(db)
    count = service.mark_all_read(user.tenant_id, user.id)
    db.commit()
    return {"message": f"Marked {count} notifications as read", "count": count}


@router.post("/batch-read", status_code=200)
def batch_mark_as_read(
    data: NotificationBatchRead,
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """批量标记通知为已读。"""
    service = NotificationService(db)
    count = service.mark_batch_read(user.tenant_id, data.ids)
    db.commit()
    return {"message": f"Marked {count} notifications as read", "count": count}


@router.delete("/cleanup", status_code=200)
def cleanup_old_notifications(
    days: int = Query(30, ge=1, le=90),
    db=Depends(get_db),
    user: User = Depends(get_current_user),
):
    """清理已读的历史通知。"""
    if user.role not in ("super_admin", "admin"):
        raise HTTPException(403, "Only admins can cleanup notifications")
    service = NotificationService(db)
    count = service.cleanup_old(user.tenant_id, days)
    db.commit()
    return {"message": f"Deleted {count} old notifications", "count": count}
