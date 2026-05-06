"""认证路由。"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.user import User, UserRole
from ...core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    decode_access_token,
    get_current_user as _get_current_user,
)
from ...schemas.user import (
    Token, LoginRequest, UserCreate, UserResponse, UserUpdate, ChangePasswordRequest, SelfRegister,
)

router = APIRouter()



@router.post("/login", response_model=Token)
def login(form_data: LoginRequest, db: Session = Depends(get_db)):
    """用户登录，返回 JWT token。"""
    user = db.query(User).filter(
        (User.username == form_data.username) | (User.email == form_data.username)
    ).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账户已禁用")
    user.last_login = datetime.utcnow()
    db.commit()
    token = create_access_token({
        "sub": str(user.id),
        "role": user.role.value,
        "tenant_id": user.tenant_id,
        "is_tenant_admin": user.is_tenant_admin,
    })
    return Token(access_token=token)


@router.post("/register", response_model=UserResponse)
def register(
    user_in: UserCreate,
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """注册新用户（仅管理员可调用）。"""
    from ...core.permissions import has_permission
    if not has_permission(current_user, "users:create"):
        raise HTTPException(status_code=403, detail="无权限创建用户，请联系管理员")

    # Check if username exists
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # 普通管理员不能创建比自己权限更高的角色
    if current_user.role.value != "super_admin" and user_in.role.value in ("super_admin",):
        raise HTTPException(status_code=403, detail="无权创建超级管理员账户")

    user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role=user_in.role,
        department=user_in.department,
        phone=user_in.phone,
        mobile=user_in.mobile,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(_get_current_user)):
    """获取当前用户信息。"""
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(
    updates: UserUpdate,
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """更新当前用户信息。"""
    for field, value in updates.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password")
def change_password(
    form: ChangePasswordRequest,
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """修改密码。"""
    if not verify_password(form.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="原密码错误")
    current_user.hashed_password = get_password_hash(form.new_password)
    db.commit()
    return {"message": "密码修改成功"}


@router.post("/self-register", response_model=UserResponse, status_code=201)
def self_register(data: SelfRegister, db: Session = Depends(get_db)):
    """用户自助注册 — 自动创建租户，注册者成为租户管理员。

    SaaS 模式：每个新用户自动创建一个新租户。
    """
    import re

    # Check uniqueness
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # 1. Create tenant
    from ...models.tenant import Tenant, TenantPlan, TenantStatus
    slug = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fff]+', '-', data.company_name.lower())[:50]
    # Ensure unique slug
    from ...models.tenant import Tenant as TenantModel
    existing = db.query(TenantModel).filter(TenantModel.slug == slug).first()
    if existing:
        slug = f"{slug}-{int(datetime.utcnow().timestamp())}"

    tenant = Tenant(
        name=data.company_name,
        slug=slug,
        status=TenantStatus.ACTIVE,
        plan=TenantPlan.FREE,
        max_users=5,
        max_orders_per_month=100,
        contact_name=data.full_name,
        contact_email=data.email,
    )
    db.add(tenant)
    db.flush()

    # 2. Create user with tenant
    user = User(
        username=data.username,
        email=data.email,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        role=UserRole.VIEWER,
        tenant_id=tenant.id,
        is_tenant_admin=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
