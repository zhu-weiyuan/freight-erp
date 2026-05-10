"""全局搜索 API 路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
from ...services.search_service import global_search, search_customers, search_orders, search_shipments, search_documents

router = APIRouter()


@router.get("")
def search(
    q: str = Query("", min_length=1, description="搜索关键词"),
    module: Optional[str] = Query(None, description="指定模块: customer/order/shipment/document"),
    status: Optional[str] = Query(None, description="订单状态过滤（仅 order 模块）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """全局搜索 — 跨模块模糊搜索。

    - 不传 module → 搜索所有模块（客户/订单/货运/单证）
    - 传 module="customer" → 仅搜索客户
    - 传 module="order" + status="pending" → 搜索指定状态的订单
    """
    if module == "order":
        from ...services.search_service import search_orders as _so
        result = _so(db, q, status_filter=status, page=page, page_size=page_size)
        return {
            "keyword": q,
            "modules": [result],
            "total": result["total"],
        }

    return global_search(db, q, module=module, page=page, page_size=page_size)


# ─── 各模块独立搜索端点（方便前端单独调用） ─────────────────────

@router.get("/customers")
def search_cust(
    q: str = Query("", min_length=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """搜索客户。"""
    return search_customers(db, q, page, page_size)


@router.get("/orders")
def search_ord(
    q: str = Query("", description="关键词（模糊匹配单号/提单号/报关单号等），留空表示搜索全部"),
    status: Optional[str] = Query(None, description="订单状态过滤"),
    transport_mode: Optional[str] = Query(None, pattern=r"^(sea|air|rail|truck|multimodal)$", description="运输方式"),
    trade_term: Optional[str] = Query(None, pattern=r"^(EXW|FOB|CIF|CFR|DDP|DAP|FCA|CPT|CIP)$", description="贸易条款"),
    port_of_loading: Optional[str] = Query(None, description="装货港（模糊匹配）"),
    port_of_discharge: Optional[str] = Query(None, description="卸货港（模糊匹配）"),
    customer_id: Optional[int] = Query(None, description="客户ID（发货人或收货人）"),
    sales_person_id: Optional[int] = Query(None, description="销售人员ID"),
    date_from: Optional[str] = Query(None, description="创建日期起 (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="创建日期止 (YYYY-MM-DD)"),
    etd_from: Optional[str] = Query(None, description="预计离港日起 (YYYY-MM-DD)"),
    etd_to: Optional[str] = Query(None, description="预计离港日止 (YYYY-MM-DD)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """高级订单搜索 — 支持多条件组合过滤。

    **关键词搜索范围：** 订单号、订舱号、提单号、报关单号、备注、装/卸货港

    **高级过滤（全部可选，可组合使用）：**
    - status: pending/booking/booked/pickup_scheduled/customs_declared/loaded/in_transit/arrived/customs_cleared/delivering/completed/cancelled
    - transport_mode: sea/air/rail/truck/multimodal
    - trade_term: EXW/FOB/CIF/CFR/DDP/DAP/FCA/CPT/CIP
    - port_of_loading/port_of_discharge: 港口名称模糊匹配
    - customer_id: 发货人或收货人客户ID
    - sales_person_id: 销售人员ID
    - date_from/date_to: 创建日期范围 (YYYY-MM-DD)
    - etd_from/etd_to: 预计离港时间范围 (YYYY-MM-DD)
    """
    return search_orders(
        db, q,
        status_filter=status,
        transport_mode=transport_mode,
        trade_term=trade_term,
        port_of_loading=port_of_loading,
        port_of_discharge=port_of_discharge,
        customer_id=customer_id,
        sales_person_id=sales_person_id,
        date_from=date_from,
        date_to=date_to,
        etd_from=etd_from,
        etd_to=etd_to,
        page=page,
        page_size=page_size,
    )


@router.get("/shipments")
def search_ship(
    q: str = Query("", min_length=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """搜索货运。"""
    return search_shipments(db, q, page, page_size)


@router.get("/documents")
def search_doc(
    q: str = Query("", min_length=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """搜索单证。"""
    return search_documents(db, q, page, page_size)
