"""RBAC 权限控制。"""
from typing import Set

from fastapi import Depends, HTTPException, status

from ..core.security import get_current_user
from ..models.user import User, UserRole


# Permission matrix: role -> set of allowed permissions
_PERMISSION_MATRIX: dict[UserRole, Set[str]] = {
    UserRole.SUPER_ADMIN: {
        # All permissions
        "users:*", "customers:*", "orders:*", "shipments:*",
        "invoices:*", "schedules:*", "documents:*", "reports:*",
        "system:*", "audit:*",
    },
    UserRole.ADMIN: {
        "users:read", "users:create", "users:update",
        "customers:*", "orders:*", "shipments:*",
        "invoices:*", "schedules:*", "documents:*", "reports:*",
        "audit:view",
    },
    UserRole.SALES: {
        "customers:read", "customers:create", "customers:update",
        "orders:read", "orders:create", "orders:update",
        "shipments:read",
        "invoices:read",
        "reports:read:sales",
        "reports:export:sales",
    },
    UserRole.OPERATOR: {
        "customers:read",
        "orders:*",
        "shipments:*",
        "schedules:*",
        "documents:*",
        "invoices:read",
        "reports:read:operations",
        "reports:export:operations",
    },
    UserRole.FINANCE: {
        "customers:read",
        "orders:read",
        "shipments:read",
        "invoices:*",
        "reports:*",
    },
    UserRole.VIEWER: {
        "customers:read", "orders:read", "shipments:read",
        "invoices:read", "schedules:read", "documents:read",
        "reports:read",
    },
}


def get_permissions(role: UserRole) -> Set[str]:
    return _PERMISSION_MATRIX.get(role, set())


def has_permission(user: User, permission: str) -> bool:
    """Check if user has the given permission.

    Supports wildcard matching: 'orders:*' covers 'orders:read', 'orders:create', etc.
    """
    perms = get_permissions(user.role)
    # Exact match
    if permission in perms:
        return True
    # Wildcard match: 'orders:*' matches 'orders:read'
    parts = permission.split(":")
    if len(parts) >= 2:
        wildcard = f"{parts[0]}:*"
        if wildcard in perms:
            return True
    return False


def require_permission(permission: str):
    """FastAPI dependency that requires a specific permission."""
    def _check(current_user: User = Depends(get_current_user)):
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"缺少权限: {permission}",
            )
        return current_user
    return _check
