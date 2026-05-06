"""用户与角色模型。"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class UserRole(str, enum.Enum):
    SUPER_ADMIN = "super_admin"   # 超级管理员（全部权限）
    ADMIN = "admin"               # 管理员
    SALES = "sales"               # 销售
    OPERATOR = "operator"         # 操作
    FINANCE = "finance"           # 财务
    VIEWER = "viewer"             # 只读


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(200), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(100))
    
    role = Column(SAEnum(UserRole), default=UserRole.VIEWER, index=True)
    is_active = Column(Boolean, default=True)
    
    # Department
    department = Column(String(50))       # 部门: sales/operations/finance
    
    # Contact
    phone = Column(String(50))
    mobile = Column(String(50))
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    is_tenant_admin = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime)

    # Relationships
    tenant = relationship("Tenant", back_populates="users")
