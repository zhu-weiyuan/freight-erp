"""订单管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.order import Order
from ...schemas.order import (
    OrderCreate, OrderUpdate, OrderResponse, OrderListResponse,
)
from ...core.permissions import require_permission
from ...core.tenant import tenant_aware_query
from ...models.user import User
from ...core.notifications import notify_order_status_changed
from ...services.order_service import OrderService

router = APIRouter()


@router.get("/", response_model=dict)
def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = None,
    transport_mode: Optional[str] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("orders:read")),
):
    """订单列表（分页 + 筛选）。"""
    q = tenant_aware_query(db, Order)
    if status:
        q = q.filter(Order.status == status)
    if transport_mode:
        q = q.filter(Order.transport_mode == transport_mode)
    if keyword:
        q = q.filter(Order.order_no.ilike(f"%{keyword}%"))
    total = q.count()
    orders = q.order_by(Order.created_at.desc()).offset(skip).limit(limit).all()
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [OrderListResponse.model_validate(o) for o in orders],
    }


@router.post("/", response_model=OrderResponse, status_code=201)
async def create_order(
    data: OrderCreate,
    current_user: User = Depends(require_permission("orders:create")),
    db: Session = Depends(get_db),
):
    """创建新订单。"""
    service = OrderService(db)
    order = service.create_order(
        data=data.model_dump(exclude={"items"}),
        items=[item.model_dump() for item in data.items],
        sales_person_id=current_user.id,
    )
    # Notify (non-blocking)
    try:
        await notify_order_status_changed(order.order_no, "none", order.status.value if hasattr(order.status, 'value') else str(order.status), current_user.id)
    except Exception:
        pass
    return order


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("orders:read"))):
    """获取订单详情。"""
    order = tenant_aware_query(db, Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(order_id: int, data: OrderUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_permission("orders:update"))):
    """更新订单。"""
    order = tenant_aware_query(db, Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # Capture old status before update
    old_status_str = order.status.value if order.status else None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(order, field, value)
    db.commit()
    db.refresh(order)

    # Notify if status changed via PUT
    new_status_str = order.status.value if order.status else None
    if old_status_str != new_status_str:
        try:
            await notify_order_status_changed(
                order.order_no, old_status_str or "unknown", new_status_str or "unknown",
                current_user.id,
            )
        except Exception:
            pass  # Best-effort
    return order


@router.post("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: int,
    status_update: dict,  # {"status": "booking"}
    current_user: User = Depends(require_permission("orders:update")),
    db: Session = Depends(get_db),
):
    """更新订单状态（快捷接口，走状态机校验）。"""
    from ...services.order_service import OrderService
    from ...models.order import OrderStatus

    new_status_str = status_update.get("status")
    if not new_status_str:
        raise HTTPException(status_code=400, detail="请提供 status 字段")

    try:
        new_status = OrderStatus(new_status_str)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"无效的状态: {new_status_str}")

    service = OrderService(db)
    try:
        # Capture old status before transition
        old_order = tenant_aware_query(db, Order).filter(Order.id == order_id).first()
        old_status_str = old_order.status.value if old_order else "unknown"

        order = service.transition_status(order_id, new_status, operator_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Notify about status change (non-blocking)
    try:
        await notify_order_status_changed(
            order.order_no,
            old_status_str,
            new_status.value,
            current_user.id,
        )
    except Exception:
        pass  # Don't block the response if notification fails
    return order
