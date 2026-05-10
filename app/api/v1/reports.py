"""数据分析报表路由。"""
from datetime import date, timedelta
from typing import Optional

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from ...database import get_db
from ...core.security import get_current_user
from ...core.permissions import require_permission, get_permissions
from ...core.tenant import tenant_aware_query
from ...models.user import User
from ...services.report_service import (
    generate_customer_revenue_report,
    generate_route_volume_report,
    generate_profit_report,
    generate_monthly_summary,
    generate_order_status_report,
    generate_operator_performance_report,
    export_report_to_excel,
)
from ...services.csv_export_service import export_report_to_csv
from ...schemas.report import (
    CustomerReportRequest,
    RouteReportRequest,
    ProfitReportRequest,
    ReportRequest,
    CustomerReportResponse,
    RouteReportResponse,
    ProfitReportResponse,
    MonthlySummaryResponse,
    OrderStatusReportRequest,
    OrderStatusReportResponse,
    OperatorPerformanceRequest,
    OperatorPerformanceResponse,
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


# ─── 订单状态分析报表 ──────────────────────────────────────

@router.post("/order-status", response_model=OrderStatusReportResponse)
def order_status_analysis(
    req: OrderStatusReportRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """订单状态分析报表。

    统计各状态订单分布、阶段处理时长、瓶颈识别、运输方式分类。
    """
    result = generate_order_status_report(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
        transport_mode=req.transport_mode,
    )
    return result


@router.get("/order-status")
def order_status_quick(
    months: int = Query(3, ge=1, le=24),
    transport_mode: Optional[str] = Query(None),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的订单状态分析。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_order_status_report(db, start_date, end_date, transport_mode)


# ─── 操作员绩效报告 ──────────────────────────────────────

@router.post("/operator-performance", response_model=OperatorPerformanceResponse)
def operator_performance(
    req: OperatorPerformanceRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """操作员绩效报告。

    统计销售人员和操作人员的订单处理量、完成率、收入等绩效指标。
    """
    result = generate_operator_performance_report(
        db,
        start_date=req.start_date,
        end_date=req.end_date,
        role_filter=req.role_filter,
        department=req.department,
    )
    return result


@router.get("/operator-performance")
def operator_performance_quick(
    months: int = Query(3, ge=1, le=24),
    role_filter: Optional[str] = Query(None, pattern=r"^(sales|operator)$"),
    department: Optional[str] = Query(None),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """快捷查询：最近 N 个月的操作员绩效报告。"""
    end_date = date.today()
    start_date = end_date - timedelta(days=months * 30)
    return generate_operator_performance_report(
        db, start_date, end_date, role_filter, department
    )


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


# ─── Excel 导出 ──────────────────────────────────────────────

_REPORT_TYPE_NAMES_CN = {
    "customer_revenue": "客户收入分析",
    "route_volume": "航线货量分析",
    "profit_analysis": "利润分析",
    "monthly_summary": "月度业务汇总",
    "order_status": "订单状态分析",
    "operator_performance": "操作员绩效报告",
}

# ── 报表导出权限控制 ──────────────────────────────────────

# 各角色可访问的报表类型（用于细粒度控制）
_REPORT_ACCESS_BY_ROLE = {
    "super_admin": {"customer_revenue", "route_volume", "profit_analysis", "monthly_summary", "order_status", "operator_performance"},
    "admin": {"customer_revenue", "route_volume", "profit_analysis", "monthly_summary", "order_status", "operator_performance"},
    "sales": {"customer_revenue", "monthly_summary", "order_status"},
    "operator": {"route_volume", "monthly_summary", "order_status"},
    "finance": {"customer_revenue", "profit_analysis", "monthly_summary", "invoice"},
    "viewer": set(),  # VIEWER 只能查看报表数据，不能导出
}


def _check_export_permission(user: User, report_type: str):
    """检查用户是否有权限导出指定类型的报表。

    权限判定逻辑：
    1. SUPER_ADMIN/ADMIN/FINANCE 有 reports:* ，自动允许所有导出
    2. SALES/OPERATOR 有 reports:export:sales / reports:export:operations，只允许特定报表类型
    3. VIEWER 无任何导出权限
    """
    from ...core.permissions import has_permission

    # SUPER_ADMIN/ADMIN/FINANCE 有 reports:* ，直接允许（但仍需检查角色可访问的报表类型）
    has_full_reports = has_permission(user, "reports:export")
    
    # SALES/OPERATOR 等角色使用角色特定的导出权限
    role_key = user.role.value.lower()
    allowed_types = _REPORT_ACCESS_BY_ROLE.get(role_key, set())
    
    # 如果没有 reports:* 且角色不允许任何报表导出，直接拒绝
    if not has_full_reports and not allowed_types:
        raise HTTPException(
            status_code=403,
            detail=f"角色 {user.role.value} 无报表导出权限",
        )
    
    # 如果有 reports:*（超级管理员/管理员/财务），允许所有报表类型
    if has_full_reports:
        return
    
    # 角色特定权限：检查是否可访问该报表类型
    if report_type not in allowed_types:
        raise HTTPException(
            status_code=403,
            detail=f"角色 {user.role.value} 无权导出报表类型: {report_type}",
        )


def _require_export_permission(current_user: User = Depends(get_current_user)) -> User:
    """允许任何有报表导出权限的用户访问导出接口。
    
    SUPER_ADMIN/ADMIN/FINANCE 有 reports:* → 通配符匹配所有 reports 操作
    SALES 有 reports:export:sales → 角色特定导出
    OPERATOR 有 reports:export:operations → 角色特定导出
    VIEWER 无任何导出权限 → 被拒绝
    """
    from ...core.permissions import has_permission
    
    # reports:* 通配符匹配 reports:export，或者有角色特定的 export 权限
    perms = get_permissions(current_user.role)
    has_export = (
        has_permission(current_user, "reports:export") or
        any("export" in p and "reports" in p for p in perms)
    )
    if not has_export:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"缺少权限: reports:export",
        )
    return current_user


@router.get("/export/{report_type}")
def export_report(
    report_type: str,
    start_date: Optional[str] = Query(None, description="起始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    # customer_revenue 参数
    min_order_count: int = Query(0, ge=0, description="最少订单数过滤（客户收入报表）"),
    sort_by: str = Query("revenue", description="排序字段"),
    limit: int = Query(200, ge=1, le=500, description="返回条数上限"),
    # route_volume / order_status 参数
    transport_mode: Optional[str] = Query(None, description="运输方式过滤（航线/状态报表）"),
    # operator_performance 参数
    role_filter: Optional[str] = Query(None, pattern=r"^(sales|operator)$", description="角色过滤（绩效报表）"),
    department: Optional[str] = Query(None, description="部门过滤（绩效报表）"),
    # profit_analysis 参数
    dimension: str = Query("customer", description="分析维度（利润分析报表）"),
    currency: Optional[str] = Query(None, description="币种过滤（利润分析报表）"),
    db=Depends(get_db),
    _user: User = Depends(_require_export_permission),
):
    """
    导出报表为 Excel 文件。

    **权限要求：** `reports:export` — SUPER_ADMIN/ADMIN/FINANCE 可导出全部报表，
    SALES 可导出客户收入/月度汇总/订单状态，OPERATOR 可导出航线货量/月度汇总/订单状态。

    支持的报表类型：
    - customer_revenue: 客户收入分析
    - route_volume: 航线货量分析
    - profit_analysis: 利润分析
    - monthly_summary: 月度业务汇总
    - order_status: 订单状态分析
    - operator_performance: 操作员绩效报告

    返回 .xlsx 文件，可直接下载。
    """
    # 细粒度权限检查
    _check_export_permission(_user, report_type)

    # 解析日期
    sd = None
    ed = None
    if start_date:
        sd = date.fromisoformat(start_date)
    if end_date:
        ed = date.fromisoformat(end_date)

    # 生成 Excel
    try:
        excel_bytes = export_report_to_excel(
            report_type=report_type,
            db=db,
            start_date=sd,
            end_date=ed,
            min_order_count=min_order_count,
            sort_by=sort_by,
            limit=limit,
            transport_mode=transport_mode,
            role_filter=role_filter,
            department=department,
            dimension=dimension,
            currency=currency,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 构建文件名（ASCII-safe 用于 HTTP header，中文名用 RFC 5987 UTF-8 编码）
    cn_name = _REPORT_TYPE_NAMES_CN.get(report_type, report_type)
    today_str = date.today().strftime("%Y%m%d")
    ascii_filename = f"{report_type}_{today_str}.xlsx"
    utf8_filename = quote(f"{cn_name}_{today_str}.xlsx")

    return Response(
        content=excel_bytes.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{ascii_filename}"'
                f"; filename*=UTF-8''{utf8_filename}"
            ),
        },
    )


# ─── CSV 导出 ──────────────────────────────────────────────

@router.get("/export/csv/{report_type}")
def export_report_csv(
    report_type: str,
    start_date: Optional[str] = Query(None, description="起始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    min_order_count: int = Query(0, ge=0),
    sort_by: str = Query("revenue"),
    limit: int = Query(200, ge=1, le=500),
    transport_mode: Optional[str] = Query(None),
    role_filter: Optional[str] = Query(None, pattern=r"^(sales|operator)$"),
    department: Optional[str] = Query(None),
    dimension: str = Query("customer"),
    currency: Optional[str] = Query(None),
    db=Depends(get_db),
    _user: User = Depends(_require_export_permission),
):
    """
    导出报表为 CSV 文件。

    **权限要求：** `reports:export` — 同 Excel 导出的角色限制。

    相比 Excel，CSV 更轻量、兼容性更好，适合移动端和自动化场景。
    使用 UTF-8 BOM 编码，Excel 可直接打开中文内容。

    支持的报表类型同 /export/{report_type}。
    """
    # 细粒度权限检查
    _check_export_permission(_user, report_type)

    sd = date.fromisoformat(start_date) if start_date else None
    ed = date.fromisoformat(end_date) if end_date else None

    try:
        csv_bytes = export_report_to_csv(
            report_type=report_type,
            db=db,
            start_date=sd,
            end_date=ed,
            min_order_count=min_order_count,
            sort_by=sort_by,
            limit=limit,
            transport_mode=transport_mode,
            role_filter=role_filter,
            department=department,
            dimension=dimension,
            currency=currency,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    cn_name = _REPORT_TYPE_NAMES_CN.get(report_type, report_type)
    today_str = date.today().strftime("%Y%m%d")
    ascii_filename = f"{report_type}_{today_str}.csv"
    utf8_filename = quote(f"{cn_name}_{today_str}.csv")

    return Response(
        content=csv_bytes.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{ascii_filename}"'
                f"; filename*=UTF-8''{utf8_filename}"
            ),
        },
    )
