"""汇率管理模型。"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, Date, Text, UniqueConstraint, ForeignKey

from ..database import Base


class ExchangeRate(Base):
    """汇率记录 — 支持多币种对基准货币的汇率管理。"""
    __tablename__ = "exchange_rates"

    id = Column(Integer, primary_key=True, index=True)

    # 货币对
    base_currency = Column(String(10), nullable=False, default="USD")   # 基准货币（通常为 USD）
    target_currency = Column(String(10), nullable=False)                # 目标货币（如 CNY, EUR）

    # 汇率数据
    rate = Column(Float, nullable=False)                                # 汇率值（1 base = ? target）
    rate_date = Column(Date, nullable=False, default=date.today)        # 汇率生效日期

    # 来源
    source = Column(String(50), default="manual")                       # manual/ecb/pbooc/xe
    source_url = Column(Text)                                           # 数据来源链接

    # 元信息
    created_by = Column(Integer, ForeignKey("users.id"))                # 录入人
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        # 同一货币对在同一天只能有一条记录
        UniqueConstraint("base_currency", "target_currency", "rate_date", name="uq_currency_pair_date"),
    )


class Currency(Base):
    """币种字典 — 管理支持的币种列表。"""
    __tablename__ = "currencies"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(10), unique=True, nullable=False, index=True)  # ISO 4217 代码
    name = Column(String(100), nullable=False)                          # 币种名称
    symbol = Column(String(10))                                         # 符号 (¥, $, €)
    is_active = Column(Integer, default=1)                              # 是否启用
    is_base = Column(Integer, default=0)                                # 是否为基准货币
    created_at = Column(DateTime, default=datetime.utcnow)
