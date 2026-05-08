"""多租户模型。"""
import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Enum as SAEnum
from sqlalchemy.orm import relationship

from ..database import Base


class TenantStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


class TenantPlan(str, enum.Enum):
    FREE = "free"
    BASIC = "basic"
    PRO = "pro"
    ENTERPRISE = "enterprise"


# 各 plan 的默认配额
_PLAN_DEFAULTS = {
    TenantPlan.FREE: {"max_users": 5, "max_orders_per_month": 100},
    TenantPlan.BASIC: {"max_users": 20, "max_orders_per_month": 1000},
    TenantPlan.PRO: {"max_users": 100, "max_orders_per_month": None},
    TenantPlan.ENTERPRISE: {"max_users": None, "max_orders_per_month": None},
}


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(50), unique=True, nullable=False, index=True)
    status = Column(SAEnum(TenantStatus), default=TenantStatus.ACTIVE, index=True)
    plan = Column(SAEnum(TenantPlan), default=TenantPlan.FREE, index=True)

    # 配额
    max_users = Column(Integer, nullable=True)  # None = unlimited
    max_orders_per_month = Column(Integer, nullable=True)  # None = unlimited

    # 联系信息
    contact_name = Column(String(100))
    contact_email = Column(String(200))
    contact_phone = Column(String(50))

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # 关系
    users = relationship("User", back_populates="tenant")
    notifications = relationship("Notification", back_populates="tenant", cascade="all, delete-orphan")

    @staticmethod
    def _plan_defaults(plan: TenantPlan) -> dict:
        return _PLAN_DEFAULTS.get(plan, _PLAN_DEFAULTS[TenantPlan.FREE])
