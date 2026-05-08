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
from datetime import datetime

from ...schemas.tenant_invite import (
    InviteCreate, InviteAccept, InviteResponse, InviteListResponse,
)
from ...schemas.user import Token
from ...core.security import get_current_user, get_password_hash, create_access_token
from ...models.user import User, UserRole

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


# ─── 配额管理端点（放在 /{tenant_id} 之前，避免路由冲突） ─────────────

@router.get("/quota")
def get_quota(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取当前租户的配额状态（用户数 + 月度订单数）。"""
    from ...services.quota_service import get_quota_status

    tenant_id = _user.tenant_id
    return get_quota_status(db, tenant_id=tenant_id)


@router.get("/quota/users")
def get_user_quota(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取用户数配额详情。"""
    from ...services.quota_service import check_user_quota

    return check_user_quota(db, tenant_id=_user.tenant_id)


@router.get("/quota/orders")
def get_order_quota(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取月度订单数配额详情。"""
    from ...services.quota_service import check_order_quota

    return check_order_quota(db, tenant_id=_user.tenant_id)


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


# ── Invite sub-routes ──────────────────────────────────────────────

@router.get("/{tenant_id}/invites", response_model=InviteListResponse)
def list_invites(
    tenant_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """查询租户邀请列表（仅 super_admin）。"""
    from ...models.tenant_invite import TenantInvite

    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")

    q = db.query(TenantInvite).filter(TenantInvite.tenant_id == tenant_id)
    total = q.count()
    items = q.order_by(TenantInvite.created_at.desc()).offset(skip).limit(limit).all()
    return InviteListResponse(total=total, skip=skip, limit=limit, items=items)


@router.post("/{tenant_id}/invites", response_model=InviteResponse, status_code=201)
def create_invite(
    tenant_id: int,
    data: InviteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(_require_super_admin),
):
    """创建租户邀请（仅 super_admin）。"""
    from ...models.tenant_invite import TenantInvite, InviteStatus

    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")

    # Check if email already has a pending invite for this tenant
    from ...models.tenant_invite import TenantInvite as TI
    existing = db.query(TI).filter(
        TI.tenant_id == tenant_id,
        TI.email == data.email,
        TI.status == InviteStatus.PENDING,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="该邮箱已有待接受的邀请")

    invite = TenantInvite.create_invite(
        tenant_id=tenant_id,
        email=data.email,
        role=data.role,
        created_by=current_user.id,
        expires_days=data.expires_days,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return invite


@router.delete("/{tenant_id}/invites/{invite_id}")
def revoke_invite(
    tenant_id: int,
    invite_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(_require_super_admin),
):
    """撤销邀请（仅 super_admin）。"""
    from ...models.tenant_invite import TenantInvite, InviteStatus

    invite = db.query(TenantInvite).filter(
        TenantInvite.id == invite_id,
        TenantInvite.tenant_id == tenant_id,
    ).first()
    if not invite:
        raise HTTPException(status_code=404, detail="邀请不存在")
    if invite.status != InviteStatus.PENDING:
        raise HTTPException(status_code=400, detail="邀请已处理，无法撤销")

    invite.status = InviteStatus.REVOKED
    db.commit()
    return {"message": "邀请已撤销"}


@router.post("/invites/accept", response_model=Token, status_code=201)
def accept_invite(
    data: InviteAccept,
    db: Session = Depends(get_db),
):
    """接受邀请 — 创建用户并加入租户。无需登录。

    被邀请者提供 token + 注册信息，系统自动创建账户并关联到对应租户。
    """
    from ...models.tenant_invite import TenantInvite, InviteStatus

    invite = db.query(TenantInvite).filter(TenantInvite.token == data.token).first()
    if not invite:
        raise HTTPException(status_code=404, detail="邀请链接无效")

    if not invite.is_valid():
        raise HTTPException(status_code=400, detail="邀请已过期或已被处理")

    # Check email match if specified
    if invite.email:
        # Derive email from username for basic check; full email verified at registration
        pass  # Email verification happens during user creation

    # Check uniqueness
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")

    # Determine the email to use: invite's email or derive from username
    user_email = invite.email or f"{data.username}@invite.local"
    if db.query(User).filter(User.email == user_email).first():
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # Create user in the invited tenant
    try:
        role = UserRole(data.role)
    except ValueError:
        role = UserRole.VIEWER

    user = User(
        username=data.username,
        email=user_email,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        role=role,
        tenant_id=invite.tenant_id,
        is_tenant_admin=False,
    )
    db.add(user)
    db.flush()

    # Mark invite as accepted
    invite.status = InviteStatus.ACCEPTED
    invite.accepted_by = user.id
    invite.accepted_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    # Return JWT token so the user is logged in immediately
    token = create_access_token({
        "sub": str(user.id),
        "role": user.role.value,
        "tenant_id": user.tenant_id,
        "is_tenant_admin": user.is_tenant_admin,
    })
    return Token(access_token=token)

