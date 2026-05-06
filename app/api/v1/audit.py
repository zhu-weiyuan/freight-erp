"""审计日志查询 API。"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.audit import AuditLog
from ...schemas.audit import AuditLogResponse, AuditLogListResponse
from .auth import _get_current_user
from ...core.tenant import tenant_aware_query, get_current_tenant_id, is_super_admin
from ...models.user import User

router = APIRouter()


@router.get("/", response_model=AuditLogListResponse)
def list_audit_logs(
    user_id: Optional[int] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """查询审计日志（仅管理员可见）。"""
    from ...core.permissions import has_permission
    if not has_permission(current_user, "audit:view"):
        raise Exception("无权限查看审计日志")

    q = tenant_aware_query(db, AuditLog)
    if user_id:
        q = q.filter(AuditLog.user_id == user_id)
    if action:
        q = q.filter(AuditLog.action == action)
    if resource_type:
        q = q.filter(AuditLog.resource_type == resource_type)
    if start_date:
        q = q.filter(AuditLog.created_at >= start_date)
    if end_date:
        q = q.filter(AuditLog.created_at <= end_date)

    total = q.count()
    logs = q.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()

    return AuditLogListResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[AuditLogResponse.model_validate(log) for log in logs],
    )


@router.get("/{log_id}", response_model=AuditLogResponse)
def get_audit_log(
    log_id: int,
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """查看单条审计日志详情。"""
    from ...core.permissions import has_permission
    if not has_permission(current_user, "audit:view"):
        raise Exception("无权限查看审计日志")

    log = tenant_aware_query(db, AuditLog).filter(AuditLog.id == log_id).first()
    if not log:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="审计日志不存在")
    return AuditLogResponse.model_validate(log)
