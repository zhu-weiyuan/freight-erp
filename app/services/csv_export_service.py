"""CSV 报表导出服务。

为所有报表类型提供 CSV 格式导出，相比 Excel：
- 文件更小（纯文本）
- 兼容性更好（任何电子表格软件、命令行工具、数据库导入）
- 适合移动端和自动化场景
- UTF-8 BOM 编码确保 Excel 正确打开中文内容
"""
import codecs
import csv
import io
from datetime import date, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from .report_service import (
    generate_customer_revenue_report,
    generate_route_volume_report,
    generate_profit_report,
    generate_monthly_summary,
    generate_order_status_report,
    generate_operator_performance_report,
)


# ── 报表类型 → CSV 列定义 ─────────────────────────────────────

_CSV_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "customer_revenue": [
        ("customer_name", "客户名称"),
        ("company_name", "公司名"),
        ("order_count", "订单数"),
        ("receivable", "应收总额"),
        ("paid", "已收金额"),
        ("unpaid", "未收金额"),
        ("payable", "应付成本"),
        ("profit", "利润"),
        ("margin_pct", "利润率(%)"),
        ("avg_order_value", "平均订单价值"),
    ],
    "route_volume": [
        ("route", "航线"),
        ("pol", "装货港"),
        ("pod", "卸货港"),
        ("order_count", "订单数"),
        ("container_count", "集装箱数"),
        ("total_weight", "总重量(KG)"),
        ("total_volume", "总体积(CBM)"),
        ("revenue", "收入"),
        ("profit", "利润"),
        ("avg_transit_days", "平均航程天数"),
    ],
    "profit_analysis": [
        ("dimension_value", "维度值"),
        ("receivable", "应收总额"),
        ("payable", "应付成本"),
        ("profit", "利润"),
        ("margin_pct", "利润率(%)"),
        ("order_count", "订单数"),
    ],
    "monthly_summary": [
        ("month", "月份"),
        ("order_count", "订单数"),
        ("completed_count", "完成数"),
        ("receivable", "应收总额"),
        ("payable", "应付成本"),
        ("profit", "利润"),
        ("margin_pct", "利润率(%)"),
    ],
    "order_status": [
        ("status", "状态"),
        ("count", "数量"),
        ("percentage", "占比(%)"),
    ],
    "operator_performance": [
        ("name", "姓名"),
        ("role", "角色"),
        ("department", "部门"),
        ("order_count", "订单数"),
        ("completed_count", "完成数"),
        ("completion_rate", "完成率(%)"),
        ("total_containers", "总箱数"),
        ("revenue", "收入"),
    ],
}

# 报表数据键映射（从服务返回的 dict 中提取 items 列表）
_CSV_ITEM_KEYS: dict[str, str] = {
    "customer_revenue": "items",
    "route_volume": "items",
    "profit_analysis": "items",
    "monthly_summary": "items",
    "order_status": "status_distribution",
    "operator_performance": "sales_performance",
}

# 报表中文名称
_CSV_REPORT_NAMES: dict[str, str] = {
    "customer_revenue": "客户收入分析",
    "route_volume": "航线货量分析",
    "profit_analysis": "利润分析",
    "monthly_summary": "月度业务汇总",
    "order_status": "订单状态分析",
    "operator_performance": "操作员绩效报告",
}


def _format_csv_value(val, key: str) -> str:
    """格式化 CSV 单元格值。"""
    if val is None:
        return ""
    if isinstance(val, float):
        # 百分比字段保留2位小数，金额也保留2位
        return f"{val:.2f}"
    if isinstance(val, bool):
        return "是" if val else "否"
    return str(val)


def _build_csv(report_type: str, data: dict) -> io.BytesIO:
    """
    将报表数据构建为 CSV 文件。

    Returns:
        io.BytesIO: CSV 文件内容（UTF-8 BOM 编码）
    """
    columns = _CSV_COLUMNS.get(report_type)
    if not columns:
        raise ValueError(f"不支持的报表类型: {report_type}")

    item_key = _CSV_ITEM_KEYS.get(report_type, "items")
    items = data.get(item_key, [])

    # 使用 UTF-8 BOM 确保 Excel 正确识别中文
    output = io.BytesIO()
    # BOM header for Excel compatibility
    output.write(codecs.BOM_UTF8)

    writer = csv.writer(output, lineterminator="\n")

    # 写入标题行（报表名称 + 期间）
    report_name = _CSV_REPORT_NAMES.get(report_type, report_type)
    start = data.get("start_date", "")
    end = data.get("end_date", "")
    writer.writerow([f"{report_name} ({start} ~ {end})"])

    # 写入空行
    writer.writerow([])

    # 写入列头（中文标签）
    headers_cn = [label for _, label in columns]
    writer.writerow(headers_cn)

    # 写入数据行
    for item in items:
        row = []
        for key, _label in columns:
            val = item.get(key)
            row.append(_format_csv_value(val, key))
        writer.writerow(row)

    output.seek(0)
    return output


def export_report_to_csv(
    report_type: str,
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    **kwargs,
) -> io.BytesIO:
    """
    统一 CSV 导出入口。

    Args:
        report_type: 报表类型
        db: 数据库会话
        start_date: 起始日期（默认最近3个月）
        end_date: 截止日期（默认今天）
        **kwargs: 传递给对应服务函数的额外参数

    Returns:
        io.BytesIO: CSV 文件内容
    """
    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = end_date - timedelta(days=90)

    # 根据类型调用对应服务函数
    if report_type == "customer_revenue":
        data = generate_customer_revenue_report(
            db, start_date=start_date, end_date=end_date,
            min_order_count=kwargs.get("min_order_count", 0),
            sort_by=kwargs.get("sort_by", "revenue"),
            limit=kwargs.get("limit", 200),
        )
    elif report_type == "route_volume":
        data = generate_route_volume_report(
            db, start_date=start_date, end_date=end_date,
            transport_mode=kwargs.get("transport_mode"),
            sort_by=kwargs.get("sort_by", "volume"),
            limit=kwargs.get("limit", 200),
        )
    elif report_type == "profit_analysis":
        data = generate_profit_report(
            db, start_date=start_date, end_date=end_date,
            dimension=kwargs.get("dimension", "customer"),
            currency=kwargs.get("currency"),
        )
    elif report_type == "monthly_summary":
        data = generate_monthly_summary(db, start_date=start_date, end_date=end_date)
    elif report_type == "order_status":
        data = generate_order_status_report(
            db, start_date=start_date, end_date=end_date,
            transport_mode=kwargs.get("transport_mode"),
        )
    elif report_type == "operator_performance":
        data = generate_operator_performance_report(
            db, start_date=start_date, end_date=end_date,
            role_filter=kwargs.get("role_filter"),
            department=kwargs.get("department"),
        )
    else:
        raise ValueError(f"不支持的报表类型: {report_type}")

    return _build_csv(report_type, data)
