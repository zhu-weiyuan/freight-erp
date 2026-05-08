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
    if module == "order" and status:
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
    q: str = Query("", min_length=1),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """搜索订单。"""
    return search_orders(db, q, status_filter=status, page=page, page_size=page_size)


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
