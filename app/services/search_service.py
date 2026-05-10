"""全局搜索服务 — 跨模块模糊搜索。

支持按关键词搜索客户、订单、货运、单证，返回统一格式的结果列表。
使用 SQLite LIKE 实现（生产环境可替换为 FTS5 / PostgreSQL full-text search）。
支持多条件组合过滤（日期范围、状态、运输方式、贸易条款、港口等）。
"""
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from ..core.tenant import tenant_aware_query
from ..models.customer import Customer
from ..models.order import Order, OrderStatus
from ..models.shipment import Shipment
from ..models.document import Document


def _like(pattern: str):
    """构建 LIKE 模式。"""
    return f"%{pattern}%"


# ─── 客户搜索 ─────────────────────────────────────────────

def search_customers(
    db: Session,
    keyword: str,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """搜索客户 — 公司名/联系人/电话模糊匹配。"""
    pattern = _like(keyword)
    q = (
        tenant_aware_query(db, Customer)
        .filter(
            Customer.name.like(pattern)
            | Customer.address.like(pattern)
            | Customer.industry.like(pattern)
            | Customer.country.like(pattern)
            | Customer.city.like(pattern)
        )
        .order_by(Customer.name.asc())
    )

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "type": "customer",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "type": c.customer_type.value if hasattr(c.customer_type, 'value') else (c.customer_type or ""),
                "city": c.city or "",
                "country": c.country or "",
                "status": c.status or "active",
                "link": f"/customers/{c.id}",
            }
            for c in items
        ],
    }


# ─── 订单搜索 ─────────────────────────────────────────────

def search_orders(
    db: Session,
    keyword: str,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    # ── 高级过滤参数 ──
    transport_mode: Optional[str] = None,
    trade_term: Optional[str] = None,
    port_of_loading: Optional[str] = None,
    port_of_discharge: Optional[str] = None,
    customer_id: Optional[int] = None,
    sales_person_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    etd_from: Optional[str] = None,
    etd_to: Optional[str] = None,
) -> dict:
    """搜索订单 — 单号/提单号/报关单号/客户名模糊匹配 + 多条件组合过滤。

    高级过滤参数（全部可选）：
    - transport_mode: sea/air/rail/truck/multimodal
    - trade_term: EXW/FOB/CIF/CFR/DDP/DAP/FCA/CPT/CIP
    - port_of_loading/port_of_discharge: 港口名称模糊匹配
    - customer_id: 发货人或收货人客户ID
    - sales_person_id: 销售人员ID
    - date_from/date_to: 创建日期范围 (YYYY-MM-DD)
    - etd_from/etd_to: 预计离港时间范围 (YYYY-MM-DD)
    """
    pattern = _like(keyword) if keyword else "%%"
    q = tenant_aware_query(db, Order).filter(
        Order.order_no.like(pattern)
        | Order.booking_no.like(pattern)
        | Order.bl_no.like(pattern)
        | Order.customs_decl_no.like(pattern)
        | Order.remarks.like(pattern)
        | Order.port_of_loading.like(pattern)
        | Order.port_of_discharge.like(pattern)
    )

    # 状态过滤
    if status_filter:
        q = q.filter(Order.status == status_filter)

    # 运输方式过滤
    if transport_mode:
        q = q.filter(Order.transport_mode == transport_mode)

    # 贸易条款过滤
    if trade_term:
        q = q.filter(Order.trade_term == trade_term)

    # 港口模糊匹配（独立于关键词搜索）
    if port_of_loading:
        q = q.filter(Order.port_of_loading.like(_like(port_of_loading)))
    if port_of_discharge:
        q = q.filter(Order.port_of_discharge.like(_like(port_of_discharge)))

    # 客户过滤（发货人或收货人）
    if customer_id:
        q = q.filter(
            (Order.shipper_id == customer_id) | (Order.consignee_id == customer_id)
        )

    # 销售人员过滤
    if sales_person_id:
        q = q.filter(Order.sales_person_id == sales_person_id)

    # 创建日期范围
    if date_from:
        q = q.filter(Order.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        # 包含当天整天 — 用次日 00:00:00 作为上界（开区间）
        next_day = date.fromisoformat(date_to) + timedelta(days=1)
        q = q.filter(Order.created_at < datetime.fromisoformat(next_day.isoformat()))

    # ETD 日期范围
    if etd_from:
        q = q.filter(Order.etd >= datetime.fromisoformat(etd_from))
    if etd_to:
        next_day = date.fromisoformat(etd_to) + timedelta(days=1)
        q = q.filter(Order.etd < datetime.fromisoformat(next_day.isoformat()))

    total = q.count()
    items = (
        q.order_by(Order.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "type": "order",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": o.id,
                "order_no": o.order_no,
                "status": o.status.value if hasattr(o.status, 'value') else o.status,
                "transport_mode": o.transport_mode.value if hasattr(o.transport_mode, 'value') else (o.transport_mode or ""),
                "trade_term": o.trade_term.value if hasattr(o.trade_term, 'value') else (o.trade_term or ""),
                "port_of_loading": o.port_of_loading or "",
                "port_of_discharge": o.port_of_discharge or "",
                "etd": o.etd.isoformat() if o.etd else None,
                "eta": o.eta.isoformat() if o.eta else None,
                "container_type": o.container_type or "",
                "container_count": o.container_count or 0,
                "total_weight": o.total_weight or 0,
                "sales_person_id": o.sales_person_id,
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "link": f"/orders/{o.id}",
            }
            for o in items
        ],
    }


# ─── 货运搜索 ─────────────────────────────────────────────

def search_shipments(
    db: Session,
    keyword: str,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """搜索货运 — 运单号/箱号/封条号模糊匹配。"""
    pattern = _like(keyword)
    q = tenant_aware_query(db, Shipment).filter(
        Shipment.shipment_no.like(pattern)
        | Shipment.container_no.like(pattern)
        | Shipment.seal_no.like(pattern)
    )

    total = q.count()
    items = (
        q.order_by(Shipment.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "type": "shipment",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": s.id,
                "shipment_no": s.shipment_no,
                "container_no": s.container_no or "",
                "seal_no": s.seal_no or "",
                "status": s.status.value if hasattr(s.status, 'value') else s.status,
                "departed_at": s.departed_at.isoformat() if s.departed_at else None,
                "arrived_at": s.arrived_at.isoformat() if s.arrived_at else None,
                "link": f"/shipments/{s.id}",
            }
            for s in items
        ],
    }


# ─── 单证搜索 ─────────────────────────────────────────────

def search_documents(
    db: Session,
    keyword: str,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """搜索单证 — 单证编号/参考号/发货人/收货人模糊匹配。"""
    pattern = _like(keyword)
    q = tenant_aware_query(db, Document).filter(
        Document.doc_no.like(pattern)
        | Document.reference_no.like(pattern)
        | Document.title.like(pattern)
        | Document.shipper_name.like(pattern)
        | Document.consignee_name.like(pattern)
        | Document.cargo_description.like(pattern)
    )

    total = q.count()
    items = (
        q.order_by(Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "type": "document",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": d.id,
                "doc_no": d.doc_no,
                "doc_type": d.doc_type.value if hasattr(d.doc_type, 'value') else (d.doc_type or ""),
                "status": d.status.value if hasattr(d.status, 'value') else d.status,
                "title": d.title or "",
                "shipper_name": d.shipper_name or "",
                "consignee_name": d.consignee_name or "",
                "link": f"/documents/{d.id}",
            }
            for d in items
        ],
    }


# ─── 全局统一搜索 ─────────────────────────────────────────────

SEARCH_MODULES = {
    "customer": search_customers,
    "customers": search_customers,
    "order": search_orders,
    "orders": search_orders,
    "shipment": search_shipments,
    "shipments": search_shipments,
    "document": search_documents,
    "documents": search_documents,
}


def global_search(
    db: Session,
    keyword: str,
    module: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """
    全局搜索入口。

    - module=None  → 搜索所有模块，合并结果（每个模块取前 N 条）
    - module="customer" → 仅搜索指定模块
    """
    if not keyword or len(keyword.strip()) < 1:
        return {
            "keyword": keyword,
            "modules": [],
            "total": 0,
        }

    keyword = keyword.strip()

    if module and module in SEARCH_MODULES:
        # 单模块搜索
        result = SEARCH_MODULES[module](db, keyword, page, page_size)
        return {
            "keyword": keyword,
            "modules": [result],
            "total": result["total"],
        }

    # 多模块搜索 — 每个模块取前 N 条，合并返回
    modules_results = []
    total = 0
    for mod_name, search_fn in SEARCH_MODULES.items():
        if mod_name in ("customers", "orders", "shipments", "documents"):
            continue  # skip aliases
        result = search_fn(db, keyword, page=1, page_size=page_size)
        modules_results.append(result)
        total += result["total"]

    return {
        "keyword": keyword,
        "modules": modules_results,
        "total": total,
    }
