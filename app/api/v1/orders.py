"""订单管理路由。"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.order import Order, OrderItem
from ...schemas.order import (
    OrderCreate, OrderUpdate, OrderResponse, OrderListResponse,
    OrderItemCreate, OrderItemResponse,
)
from ...core.security import get_current_user
from ...core.permissions import require_permission
from ...models.user import User
from ...core.notifications import notify_order_status_changed

router = APIRouter()


def _generate_order_no() -> str:
    """生成订单号: FF + YYYYMMDD + 6位随机数。"""
    date_str = datetime.utcnow().strftime("%Y%m%d")
    rand_str = uuid.uuid4().hex[:6].upper()
    return f"FF{date_str}{rand_str}"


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
    q = db.query(Order)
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


@router.post("/", response_model=OrderResponse)
async def create_order(
    data: OrderCreate,
    current_user: User = Depends(require_permission("orders:create")),
    db: Session = Depends(get_db),
):
    """创建新订单。"""
    order_no = _generate_order_no()
    order_data = data.model_dump(exclude={"items"})
    order_data["order_no"] = order_no
    order_data["sales_person_id"] = current_user.id
    order = Order(**order_data)
    db.add(order)
    db.flush()
    for item_in in data.items:
        item = OrderItem(order_id=order.id, **item_in.model_dump())
        db.add(item)
    db.commit()
    db.refresh(order)
    # Notify
    await notify_order_status_changed(order_no, "none", order.status, current_user.id)
    return order


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("orders:read"))):
    """获取订单详情。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


@router.put("/{order_id}", response_model=OrderResponse)
def update_order(order_id: int, data: OrderUpdate, db: Session = Depends(get_db), _user: User = Depends(require_permission("orders:update"))):
    """更新订单。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(order, field, value)
    db.commit()
    db.refresh(order)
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
        old_order = db.query(Order).filter(Order.id == order_id).first()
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
