"""租户管理 API — 仅 super_admin 可访问。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.tenant import Tenant, TenantStatus, TenantPlan
from ...schemas.tenant import (
    TenantCreate, TenantUpdate, TenantResponse, TenantListResponse, TenantStats,
)
from ...core.security import get_current_user
from ...models.user import User

router = APIRouter()


def _require_super_admin(user: User = Depends(get_current_user)):
    """仅允许 super_admin 操作租户。"""
    if user.role.value != "super_admin":
        raise HTTPException(status_code=403, detail="只有超级管理员可以管理租户")
    return user


@router.get("/", response_model=TenantListResponse)
def list_tenants(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = None,
    plan: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """查询租户列表（仅 super_admin）。"""
    q = db.query(Tenant)
    if status:
        q = q.filter(Tenant.status == status)
    if plan:
        q = q.filter(Tenant.plan == plan)
    total = q.count()
    items = q.order_by(Tenant.created_at.desc()).offset(skip).limit(limit).all()
    return TenantListResponse(total=total, skip=skip, limit=limit, items=items)


@router.get("/{tenant_id}", response_model=TenantResponse)
def get_tenant(
    tenant_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """获取租户详情。"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")
    return tenant


@router.post("/", response_model=TenantResponse, status_code=201)
def create_tenant(
    data: TenantCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """创建租户。"""
    # Generate slug from name if not provided
    import re
    slug = data.slug or re.sub(r'[^a-zA-Z0-9\u4e00-\u9fff]+', '-', data.name.lower())[:50]

    # Check uniqueness
    existing = db.query(Tenant).filter(Tenant.slug == slug).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"租户标识 '{slug}' 已存在")

    plan = TenantPlan(data.plan) if data.plan else TenantPlan.FREE
    defaults = Tenant._plan_defaults(plan)

    tenant = Tenant(
        name=data.name,
        slug=slug,
        status=TenantStatus.ACTIVE,
        plan=plan,
        max_users=data.max_users or defaults.get("max_users"),
        max_orders_per_month=data.max_orders_per_month or defaults.get("max_orders_per_month"),
        contact_name=data.contact_name,
        contact_email=data.contact_email,
        contact_phone=data.contact_phone,
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


@router.put("/{tenant_id}", response_model=TenantResponse)
def update_tenant(
    tenant_id: int,
    data: TenantUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """更新租户。"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "status" and value:
            setattr(tenant, field, TenantStatus(value))
        elif field == "plan" and value:
            setattr(tenant, field, TenantPlan(value))
        else:
            setattr(tenant, field, value)

    db.commit()
    db.refresh(tenant)
    return tenant


@router.get("/{tenant_id}/stats", response_model=TenantStats)
def get_tenant_stats(
    tenant_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """获取租户统计信息。"""
    from ...models.user import User as UserModel
    from ...models.order import Order
    from ...models.invoice import Invoice

    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")

    user_count = db.query(func.count(UserModel.id)).filter(UserModel.tenant_id == tenant_id).scalar() or 0
    order_count = db.query(func.count(Order.id)).filter(Order.tenant_id == tenant_id).scalar() or 0
    invoice_count = db.query(func.count(Invoice.id)).filter(Invoice.tenant_id == tenant_id).scalar() or 0

    return TenantStats(tenant_id=tenant_id, user_count=user_count, order_count=order_count, invoice_count=invoice_count)
