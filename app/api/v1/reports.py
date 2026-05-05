"""数据分析报表路由。"""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
from ...services.report_service import (
    generate_customer_revenue_report,
    generate_route_volume_report,
    generate_profit_report,
    generate_monthly_summary,
    save_report_snapshot,
)
from ...schemas.report import (
    CustomerReportRequest,
    RouteReportRequest,
    ProfitReportRequest,
    ReportRequest,
    CustomerReportResponse,
    RouteReportResponse,
    ProfitReportResponse,
    MonthlySummaryResponse,
)

router = APIRouter()


@router.post("/customer-revenue", response_model=CustomerReportResponse)
def customer_revenue(
    req: CustomerReportRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """客户收入分析报表。

    按客户维度统计：订单数、应收总额、已收金额、应付成本、利润、平均订单价值。
    """
    result = generate_customer_revenue_report(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
        min_order_count=req.min_order_count,
        sort_by=req.sort_by,
        limit=req.limit,
    )
    return result


@router.post("/route-volume", response_model=RouteReportResponse)
def route_volume(
    req: RouteReportRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """航线货量分析报表。

    按航线维度统计：订单数、集装箱数、总重量、总体积、总收入、平均航程天数。
    """
    result = generate_route_volume_report(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
        transport_mode=req.transport_mode,
        sort_by=req.sort_by,
        limit=req.limit,
    )
    return result


@router.post("/profit", response_model=ProfitReportResponse)
def profit_analysis(
    req: ProfitReportRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """利润分析报表。

    支持多维度分析：客户维度 / 航线维度 / 订单维度 / 月度维度。
    计算应收、应付、毛利、利润率。
    """
    result = generate_profit_report(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
        dimension=req.dimension,
        currency=req.currency,
    )
    return result


@router.post("/monthly-summary", response_model=MonthlySummaryResponse)
def monthly_summary(
    req: ReportRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """月度业务汇总报表。

    按月统计订单数、应收、应付、利润、利润率趋势。
    """
    result = generate_monthly_summary(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
    )
    return result


# ─── 快捷查询（GET） ──────────────────────────────────────

@router.get("/customer-revenue")
def customer_revenue_quick(
    months: int = Query(3, ge=1, le=24, description="最近几个月"),
    min_order_count: int = Query(0, ge=0),
    sort_by: str = Query("revenue", pattern=r"^(revenue|order_count|profit)$"),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的客户收入分析。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_customer_revenue_report(
        db, start_date, end_date, min_order_count, sort_by, limit,
    )


@router.get("/route-volume")
def route_volume_quick(
    months: int = Query(3, ge=1, le=24),
    transport_mode: Optional[str] = Query(None),
    sort_by: str = Query("volume", pattern=r"^(volume|revenue|order_count|profit)$"),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的航线货量分析。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_route_volume_report(
        db, start_date, end_date, transport_mode, sort_by, limit,
    )


@router.get("/profit")
def profit_quick(
    months: int = Query(3, ge=1, le=24),
    dimension: str = Query("customer", pattern=r"^(customer|route|order|monthly)$"),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的利润分析。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_profit_report(db, start_date, end_date, dimension)


@router.get("/monthly-summary")
def monthly_summary_quick(
    months: int = Query(12, ge=1, le=60),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的业务汇总。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_monthly_summary(db, start_date, end_date)
