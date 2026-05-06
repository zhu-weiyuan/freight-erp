"""多租户上下文与数据隔离。"""
from contextvars import ContextVar
from typing import Optional

from fastapi import HTTPException

# ─── Tenant Context ─────────────────────────────────────────────

# 当前请求的 tenant_id（线程安全，asyncio task 安全）
_current_tenant_id: ContextVar[Optional[int]] = ContextVar("current_tenant_id", default=None)
_current_is_super_admin: ContextVar[bool] = ContextVar("current_is_super_admin", default=False)


def set_current_tenant(tenant_id: int, is_super_admin: bool = False) -> None:
    _current_tenant_id.set(tenant_id)
    _current_is_super_admin.set(is_super_admin)


def clear_current_tenant() -> None:
    _current_tenant_id.set(None)
    _current_is_super_admin.set(False)


def get_current_tenant_id() -> Optional[int]:
    return _current_tenant_id.get()


def is_super_admin() -> bool:
    return _current_is_super_admin.get()


def require_tenant_id() -> int:
    tid = get_current_tenant_id()
    if tid is None:
        raise HTTPException(status_code=400, detail="缺少租户上下文")
    return tid


# ─── Tenant-aware Query Helper ────────────────────────────────

from sqlalchemy.orm import Session, Query as SAQuery
from sqlalchemy.orm.query import Query

# Model 类名 → 是否需要 tenant 隔离
# super_admin 可以绕过
_TENANT_AWARE_TABLES = frozenset({
    "users", "customers", "customer_contacts", "follow_up_records",
    "orders", "order_items",
    "shipments",
    "invoices", "invoice_lines",
    "documents", "document_attachments", "document_versions",
    "audit_logs",
    "charge_templates",
    "credit_limits", "credit_transactions",
    "reports",
})


def apply_tenant_filter(query: SAQuery, db: Session) -> SAQuery:
    """
    自动给 Query 追加 tenant_id 过滤。

    - super_admin 不追加（跨租户查询）
    - 非 super_admin 且当前查询的 Model 在 _TENANT_AWARE_TABLES 中 → 追加 filter
    - 如果 tenant_id 为 None（未设置上下文），也跳过（由中间件保证）
    """
    if is_super_admin():
        return query

    tenant_id = get_current_tenant_id()
    if tenant_id is None:
        return query

    # 判断查询的 Model 是否需要隔离
    if hasattr(query, "column_descriptions"):
        for desc in query.column_descriptions:
            entity = desc.get("entity") or desc.get("type")
            if entity and hasattr(entity, "__tablename__"):
                table_name = entity.__tablename__
                if table_name in _TENANT_AWARE_TABLES:
                    if hasattr(entity, "tenant_id"):
                        query = query.filter(entity.tenant_id == tenant_id)
    elif hasattr(query, "_propagate_attrs"):
        # Simple query with single entity
        pass

    return query


def tenant_aware_query(db: Session, model) -> SAQuery:
    """
    返回自动带 tenant_id 过滤的 Query。

    使用方式：
        q = tenant_aware_query(db, Order)
        orders = q.filter(Order.status == "pending").all()

    super_admin 不受限制。
    """
    q = db.query(model)
    if is_super_admin():
        return q

    tenant_id = get_current_tenant_id()
    if tenant_id is None:
        return q

    table_name = getattr(model, "__tablename__", "")
    if table_name in _TENANT_AWARE_TABLES and hasattr(model, "tenant_id"):
        q = q.filter(model.tenant_id == tenant_id)

    return q


def inject_tenant_on_create(obj, tenant_id: Optional[int] = None) -> None:
    """
    在创建对象时自动注入 tenant_id。

    使用方式：
        order = Order(...)
        inject_tenant_on_create(order)
        db.add(order)
    """
    if hasattr(obj, "tenant_id") and getattr(obj, "tenant_id") is None:
        tid = tenant_id or get_current_tenant_id()
        if tid is not None:
            obj.tenant_id = tid
