"""数据分析报表模型。"""
from datetime import datetime
from sqlalchemy import Column, Integer, DateTime, Date, Text, ForeignKey, Enum as SAEnum

from ..database import Base
import enum


class ReportType(str, enum.Enum):
    CUSTOMER_REVENUE = "customer_revenue"         # 客户收入分析
    ROUTE_VOLUME = "route_volume"                 # 航线货量分析
    PROFIT_MARGIN = "profit_margin"               # 利润分析
    MONTHLY_SUMMARY = "monthly_summary"           # 月度汇总
    CHARGE_BREAKDOWN = "charge_breakdown"         # 费用明细分析
    ORDER_STATUS = "order_status"                 # 订单状态分析
    OPERATOR_PERFORMANCE = "operator_performance" # 操作员绩效报告


class Report(Base):
    """报表快照（预计算结果，用于快速查询）。"""
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(SAEnum(ReportType), nullable=False, index=True)
    
    # 报表参数
    start_date = Column(Date, nullable=False)     # 统计起始日期
    end_date = Column(Date, nullable=False)       # 统计截止日期
    
    # 结果数据（JSON 格式存储预计算结果）
    data_json = Column(Text, nullable=False)      # 报表数据 JSON
    summary_json = Column(Text)                   # 汇总数据 JSON
    
    # 元信息
    generated_by = Column(Integer, ForeignKey("users.id"))
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    generated_at = Column(DateTime, default=datetime.utcnow)

    notes = Column(Text)
