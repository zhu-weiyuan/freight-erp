"""客户信用额度管理模型。"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, Date, Text, ForeignKey, Enum as SAEnum

from ..database import Base
import enum


class CreditStatus(str, enum.Enum):
    NORMAL = "normal"                # 正常
    WARNING = "warning"             # 预警（接近额度上限）
    EXCEEDED = "exceeded"           # 超额
    FROZEN = "frozen"               # 冻结（禁止新订单）


class CreditLimit(Base):
    """客户信用额度。"""
    __tablename__ = "credit_limits"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)

    # 额度设置
    credit_limit = Column(Float, default=0, nullable=False)       # 信用额度上限
    currency = Column(String(10), default="USD")                  # 额度币种

    # 当前状态（自动计算）
    current_usage = Column(Float, default=0)                      # 当前已用额度
    status = Column(SAEnum(CreditStatus), default=CreditStatus.NORMAL, index=True)

    # 预警阈值
    warning_threshold = Column(Float, default=0.8)                # 预警比例（80%触发）
    is_enforced = Column(Integer, default=1)                      # 是否强制检查（1=是，0=否）

    # 元信息
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CreditTransaction(Base):
    """信用额度变动记录。"""
    __tablename__ = "credit_transactions"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)

    # 变动类型
    transaction_type = Column(String(20), nullable=False)         # order_placed/invoice_paid/credit_adjusted/manual
    reference_no = Column(String(100))                            # 关联单号（订单号/发票号）

    # 金额变动
    amount_change = Column(Float, nullable=False)                 # 变动金额（正=增加使用，负=减少）
    balance_after = Column(Float, nullable=False)                 # 变动后余额
    currency = Column(String(10), default="USD")

    # 元信息
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
