"""数据分析报表 Pydantic 模型。"""
from datetime import date
from typing import Optional, List
from pydantic import BaseModel, Field


# --- 请求 ---

class ReportRequest(BaseModel):
    """通用报表请求。"""
    start_date: date = Field(..., description="统计起始日期")
    end_date: date = Field(..., description="统计截止日期")


class CustomerReportRequest(ReportRequest):
    min_order_count: int = Field(0, ge=0, description="最少订单数过滤")
    sort_by: str = Field("revenue", pattern=r"^(revenue|order_count|profit)$", description="排序字段")
    limit: int = Field(50, ge=1, le=200, description="返回条数上限")


class RouteReportRequest(ReportRequest):
    transport_mode: Optional[str] = Field(None, pattern=r"^(sea|air|rail|truck|multimodal)$", description="运输方式过滤")
    sort_by: str = Field("volume", pattern=r"^(volume|revenue|order_count|profit)$", description="排序字段")
    limit: int = Field(50, ge=1, le=200, description="返回条数上限")


class ProfitReportRequest(ReportRequest):
    dimension: str = Field("customer", pattern=r"^(customer|route|order|monthly)$", description="分析维度")
    currency: Optional[str] = Field(None, description="币种过滤（默认全币种）")


# --- 响应 ---

class CustomerRevenueItem(BaseModel):
    customer_id: int
    customer_name: str
    order_count: int
    total_receivable: float = Field(..., description="应收总额 (USD)")
    total_paid: float = Field(..., description="已收金额")
    total_payable: float = Field(..., description="应付总额 (成本)")
    profit: float = Field(..., description="利润 = 应收 - 应付")
    avg_order_value: float = Field(..., description="平均订单价值")


class CustomerReportResponse(BaseModel):
    start_date: date
    end_date: date
    total_customers: int
    total_receivable: float
    total_payable: float
    total_profit: float
    items: List[CustomerRevenueItem] = []


class RouteVolumeItem(BaseModel):
    port_of_loading: str
    port_of_discharge: str
    transport_mode: str
    order_count: int
    total_containers: int
    total_weight: float = Field(..., description="总重量 (kg)")
    total_volume: float = Field(..., description="总体积 (CBM)")
    total_revenue: float = Field(..., description="总收入")
    avg_transit_days: Optional[float] = None


class RouteReportResponse(BaseModel):
    start_date: date
    end_date: date
    total_routes: int
    total_orders: int
    items: List[RouteVolumeItem] = []


class ProfitDimensionItem(BaseModel):
    dimension_key: str          # 维度标识（客户名/航线/订单号/月份）
    dimension_label: str        # 显示名称
    receivable: float           # 应收
    payable: float              # 应付
    gross_profit: float         # 毛利
    margin_pct: float           # 利润率 (%)
    order_count: int


class ProfitReportResponse(BaseModel):
    start_date: date
    end_date: date
    dimension: str
    total_receivable: float
    total_payable: float
    total_profit: float
    avg_margin_pct: float
    items: List[ProfitDimensionItem] = []


class MonthlySummaryItem(BaseModel):
    month: str                  # "2026-01"
    order_count: int
    receivable: float
    payable: float
    profit: float
    margin_pct: float


class MonthlySummaryResponse(BaseModel):
    start_date: date
    end_date: date
    items: List[MonthlySummaryItem] = []


# --- 订单状态分析报表 ---

class OrderStatusDistributionItem(BaseModel):
    status: str
    status_cn: str
    count: int
    percentage: float


class StageDurationItem(BaseModel):
    stage: str
    stage_cn: str
    avg_days: float
    min_days: float
    max_days: float
    sample_count: int


class OrderStatusReportRequest(ReportRequest):
    transport_mode: Optional[str] = Field(None, description="运输方式过滤")


class OrderStatusReportResponse(BaseModel):
    start_date: date
    end_date: date
    total_orders: int
    status_distribution: List[OrderStatusDistributionItem] = []
    stage_durations: List[StageDurationItem] = []
    bottleneck_status: Optional[StageDurationItem] = None
    transport_mode_breakdown: dict = {}


# --- 操作员绩效报告 ---

class SalesPerformanceItem(BaseModel):
    user_id: int
    name: str
    role: str
    department: str
    order_count: int
    completed_count: int
    completion_rate: float
    total_containers: int
    total_weight: float
    total_volume: float
    revenue: float
    avg_revenue_per_order: float


class OperatorPerformanceItem(BaseModel):
    user_id: int
    name: str
    role: str
    department: str
    order_count: int
    completed_count: int
    completion_rate: float
    total_containers: int


class PerformanceSummary(BaseModel):
    total_sales_people: int
    total_operators: int
    total_orders_tracked: int
    total_revenue: float


class OperatorPerformanceRequest(ReportRequest):
    role_filter: Optional[str] = Field(None, pattern=r"^(sales|operator)$", description="角色过滤")
    department: Optional[str] = Field(None, description="部门过滤")


class OperatorPerformanceResponse(BaseModel):
    start_date: date
    end_date: date
    sales_performance: List[SalesPerformanceItem] = []
    operator_performance: List[OperatorPerformanceItem] = []
    summary: PerformanceSummary
