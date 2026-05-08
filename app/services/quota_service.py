"""租户配额管理服务。

检查并强制执行租户的用户数/月度订单数配额限制。
"""
from datetime import date, datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core.tenant import get_current_tenant_id, is_super_admin
from ..models.tenant import Tenant, TenantPlan


def _get_tenant(db: Session, tenant_id: int) -> Tenant:
    """获取租户，不存在则报错。"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="租户不存在")
    return tenant


def check_user_quota(db: Session, tenant_id: Optional[int] = None) -> dict:
    """
    检查用户数配额。

    Returns:
        {
            "tenant_id": int,
            "plan": str,
            "max_users": int|null,
            "current_users": int,
            "remaining": int|null,
            "exceeded": bool,
        }

    Raises:
        HTTPException 403 if quota exceeded and enforcement is active.
    """
    tid = tenant_id or get_current_tenant_id()
    if tid is None:
        return {"tenant_id": None, "plan": "", "max_users": None, "current_users": 0, "remaining": None, "exceeded": False}

    # Super admin bypasses quota
    if is_super_admin():
        return {"tenant_id": tid, "plan": "", "max_users": None, "current_users": 0, "remaining": None, "exceeded": False}

    tenant = _get_tenant(db, tid)

    # Resolve max_users: explicit override > plan default
    from ..models.tenant import _PLAN_DEFAULTS
    plan_defaults = _PLAN_DEFAULTS.get(tenant.plan or TenantPlan.FREE, {})
    max_users = tenant.max_users if tenant.max_users is not None else plan_defaults.get("max_users")

    # Count users in this tenant
    from ..models.user import User
    current_users = db.query(func.count(User.id)).filter(User.tenant_id == tid).scalar() or 0

    exceeded = max_users is not None and current_users >= max_users
    remaining = (max_users - current_users) if max_users is not None else None

    return {
        "tenant_id": tid,
        "plan": tenant.plan.value if tenant.plan else "",
        "max_users": max_users,
        "current_users": current_users,
        "remaining": remaining,
        "exceeded": exceeded,
    }


def enforce_user_quota(db: Session, tenant_id: Optional[int] = None) -> None:
    """
    强制执行用户数配额。如果超限则抛出 HTTPException。

    在创建新用户前调用。
    """
    info = check_user_quota(db, tenant_id)
    if info["exceeded"]:
        raise HTTPException(
            status_code=403,
            detail=(
                f"用户数配额已满 ({info['current_users']}/{info['max_users']})。"
                f"当前套餐: {info['plan']}。请升级套餐或联系管理员。"
            ),
        )


def check_order_quota(db: Session, tenant_id: Optional[int] = None) -> dict:
    """
    检查月度订单数配额。

    Returns:
        {
            "tenant_id": int,
            "plan": str,
            "max_orders_per_month": int|null,
            "current_month_orders": int,
            "remaining": int|null,
            "exceeded": bool,
        }
    """
    tid = tenant_id or get_current_tenant_id()
    if tid is None:
        return {"tenant_id": None, "plan": "", "max_orders_per_month": None, "current_month_orders": 0, "remaining": None, "exceeded": False}

    if is_super_admin():
        return {"tenant_id": tid, "plan": "", "max_orders_per_month": None, "current_month_orders": 0, "remaining": None, "exceeded": False}

    tenant = _get_tenant(db, tid)

    # Resolve max_orders: explicit override > plan default
    from ..models.tenant import _PLAN_DEFAULTS
    plan_defaults = _PLAN_DEFAULTS.get(tenant.plan or TenantPlan.FREE, {})
    max_orders = tenant.max_orders_per_month if tenant.max_orders_per_month is not None else plan_defaults.get("max_orders_per_month")

    # Count orders this month
    from ..models.order import Order
    now = datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    current_month_orders = (
        db.query(func.count(Order.id))
        .filter(Order.tenant_id == tid, Order.created_at >= month_start)
        .scalar()
    ) or 0

    exceeded = max_orders is not None and current_month_orders >= max_orders
    remaining = (max_orders - current_month_orders) if max_orders is not None else None

    return {
        "tenant_id": tid,
        "plan": tenant.plan.value if tenant.plan else "",
        "max_orders_per_month": max_orders,
        "current_month_orders": current_month_orders,
        "remaining": remaining,
        "exceeded": exceeded,
    }


def enforce_order_quota(db: Session, tenant_id: Optional[int] = None) -> None:
    """
    强制执行月度订单数配额。如果超限则抛出 HTTPException。

    在创建新订单前调用。
    """
    info = check_order_quota(db, tenant_id)
    if info["exceeded"]:
        raise HTTPException(
            status_code=403,
            detail=(
                f"本月订单数配额已满 ({info['current_month_orders']}/{info['max_orders_per_month']})。"
                f"当前套餐: {info['plan']}。请升级套餐或联系管理员。"
            ),
        )


def get_quota_status(db: Session, tenant_id: Optional[int] = None) -> dict:
    """获取租户完整配额状态（用户 + 订单）。"""
    user_info = check_user_quota(db, tenant_id)
    order_info = check_order_quota(db, tenant_id)

    # Merge
    return {
        "tenant_id": user_info["tenant_id"],
        "plan": user_info.get("plan") or order_info.get("plan", ""),
        "users": {
            "max": user_info["max_users"],
            "current": user_info["current_users"],
            "remaining": user_info["remaining"],
            "exceeded": user_info["exceeded"],
        },
        "orders_per_month": {
            "max": order_info["max_orders_per_month"],
            "current": order_info["current_month_orders"],
            "remaining": order_info["remaining"],
            "exceeded": order_info["exceeded"],
        },
    }
