"""客户管理模型。"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class CustomerType(str, enum.Enum):
    SHIPPER = "shipper"      # 发货人
    CONSIGNEE = "consignee"  # 收货人
    BOTH = "both"            # 既是发货人也是收货人


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)           # 公司名
    customer_type = Column(SAEnum(CustomerType), default=CustomerType.BOTH)
    industry = Column(String(100))                                    # 行业
    country = Column(String(100))                                     # 所在国家
    city = Column(String(100))                                        # 所在城市
    address = Column(Text)                                            # 地址
    tax_number = Column(String(50))                                   # 税号
    credit_limit = Column(Integer, default=0)                         # 信用额度（元）
    balance = Column(Integer, default=0)                              # 当前余额（应收-应付）
    status = Column(String(20), default="active")                     # active/inactive/blacklisted
    notes = Column(Text)                                              # 备注
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    contacts = relationship("CustomerContact", back_populates="customer", cascade="all, delete-orphan")
    follow_ups = relationship("FollowUpRecord", back_populates="customer", cascade="all, delete-orphan")
    orders_as_shipper = relationship("Order", foreign_keys="Order.shipper_id", back_populates="shipper")
    orders_as_consignee = relationship("Order", foreign_keys="Order.consignee_id", back_populates="consignee")


class CustomerContact(Base):
    """客户联系人。"""
    __tablename__ = "customer_contacts"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    name = Column(String(100), nullable=False)                       # 联系人姓名
    title = Column(String(100))                                      # 职位
    email = Column(String(200))                                      # 邮箱
    phone = Column(String(50))                                       # 电话
    mobile = Column(String(50))                                      # 手机
    wechat = Column(String(100))                                     # 微信
    is_primary = Column(Integer, default=0)                          # 是否主要联系人
    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("Customer", back_populates="contacts")


class FollowUpType(str, enum.Enum):
    CALL = "call"
    EMAIL = "email"
    MEETING = "meeting"
    WECHAT = "wechat"
    VISIT = "visit"
    OTHER = "other"


class FollowUpRecord(Base):
    """跟进记录。"""
    __tablename__ = "follow_up_records"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    follow_up_type = Column(SAEnum(FollowUpType), default=FollowUpType.CALL)
    content = Column(Text, nullable=False)                           # 跟进内容
    next_follow_up_date = Column(DateTime)                           # 下次跟进时间
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("Customer", back_populates="follow_ups")
