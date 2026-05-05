"""订单管理 API 路由。"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, date

from ..database import get_db
from ..models.order import Order, OrderItem, OrderStatus, TransportMode, TradeTerm
from pydantic import BaseModel, Field


router = APIRouter()


# ── Pydantic Schemas ──────────────────────────────────────────

class OrderItemCreate(BaseModel):
    description: str
    hs_code: Optional[str] = None
    quantity: int = 1
    unit: Optional[str] = None
    weight_per_unit: Optional[float] = None
    volume_per_unit: Optional[float] = None
    declared_value: Optional[float] = None
    package_type: Optional[str] = None
    package_count: Optional[int] = None


class OrderCreate(BaseModel):
    shipper_id: int
    consignee_id: int
    transport_mode: TransportMode
    trade_term: TradeTerm = TradeTerm.FOB
    port_of_loading: str
    port_of_discharge: str
    place_of_delivery: Optional[str] = None
    container_type: Optional[str] = "20GP"
    container_count: int = 1
    total_weight: Optional[float] = None
    total_volume: Optional[float] = None
    piece_count: Optional[int] = None
    pickup_date: Optional[date] = None
    currency: str = "USD"
    items: List[OrderItemCreate]
    remarks: Optional[str] = None


class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    booking_no: Optional[str] = None
    bl_no: Optional[str] = None
    customs_decl_no: Optional[str] = None
    etd: Optional[datetime] = None
    eta: Optional[datetime] = None
    total_freight: Optional[float] = None
    total_charges: Optional[float] = None
    remarks: Optional[str] = None


# ── Helpers ───────────────────────────────────────────────────

def generate_order_no(db: Session) -> str:
    """Generate order number: FF + YYYYMMDD + 4-digit sequence."""
    today = datetime.now().strftime("%Y%m%d")
    last = db.query(Order).filter(Order.order_no.like(f"FF{today}%")).order_by(Order.id.desc()).first()
    seq = (int(last.order_no[-4:]) + 1) if last else 1
    return f"FF{today}{seq:04d}"


# ── CRUD Operations ───────────────────────────────────────────

@router.get("/", response_model=dict)
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    shipper_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """订单列表。"""
    query = db.query(Order)
    
    if status:
        query = query.filter(Order.status == status)
    if shipper_id:
        query = query.filter(Order.shipper_id == shipper_id)
    if search:
        query = query.filter(
            Order.order_no.ilike(f"%{search}%") |
            Order.booking_no.ilike(f"%{search}%") |
            Order.bl_no.ilike(f"%{search}%")
        )
    
    total = query.count()
    orders = query.order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": o.id,
                "order_no": o.order_no,
                "status": o.status.value,
                "transport_mode": o.transport_mode.value,
                "shipper_name": o.shipper.name if o.shipper else None,
                "consignee_name": o.consignee.name if o.consignee else None,
                "port_of_loading": o.port_of_loading,
                "port_of_discharge": o.port_of_discharge,
                "container_type": o.container_type,
                "container_count": o.container_count,
                "etd": o.etd.isoformat() if o.etd else None,
                "eta": o.eta.isoformat() if o.eta else None,
                "bl_no": o.bl_no,
                "currency": o.currency,
                "total_freight": o.total_freight,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in orders
        ],
    }


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    """获取订单详情。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(404, "订单不存在")
    
    return {
        "id": order.id,
        "order_no": order.order_no,
        "status": order.status.value,
        "transport_mode": order.transport_mode.value,
        "trade_term": order.trade_term.value,
        "shipper": {"id": order.shipper.id, "name": order.shipper.name} if order.shipper else None,
        "consignee": {"id": order.consignee.id, "name": order.consignee.name} if order.consignee else None,
        "port_of_loading": order.port_of_loading,
        "port_of_discharge": order.port_of_discharge,
        "place_of_delivery": order.place_of_delivery,
        "container_type": order.container_type,
        "container_count": order.container_count,
        "total_weight": order.total_weight,
        "total_volume": order.total_volume,
        "piece_count": order.piece_count,
        "pickup_date": order.pickup_date.isoformat() if order.pickup_date else None,
        "etd": order.etd.isoformat() if order.etd else None,
        "eta": order.eta.isoformat() if order.eta else None,
        "booking_no": order.booking_no,
        "bl_no": order.bl_no,
        "customs_decl_no": order.customs_decl_no,
        "currency": order.currency,
        "total_freight": order.total_freight,
        "total_charges": order.total_charges,
        "items": [
            {
                "id": i.id,
                "description": i.description,
                "hs_code": i.hs_code,
                "quantity": i.quantity,
                "unit": i.unit,
                "weight_per_unit": i.weight_per_unit,
                "volume_per_unit": i.volume_per_unit,
                "package_type": i.package_type,
                "package_count": i.package_count,
            }
            for i in order.items
        ],
        "shipments": [
            {
                "id": s.id,
                "shipment_no": s.shipment_no,
                "status": s.status.value,
                "container_no": s.container_no,
                "departed_at": s.departed_at.isoformat() if s.departed_at else None,
                "arrived_at": s.arrived_at.isoformat() if s.arrived_at else None,
            }
            for s in order.shipments
        ],
        "remarks": order.remarks,
    }


@router.post("/", status_code=201)
def create_order(data: OrderCreate, db: Session = Depends(get_db)):
    """创建订单。"""
    # Validate parties exist
    if not db.query(Order).filter(Order.shipper_id == data.shipper_id).first():
        raise HTTPException(400, "发货人不存在")
    
    order_no = generate_order_no(db)
    
    order = Order(
        order_no=order_no,
        **data.model_dump(exclude={"items"}),
    )
    db.add(order)
    db.flush()  # Get order.id
    
    # Add items
    for item_data in data.items:
        item = OrderItem(order_id=order.id, **item_data.model_dump())
        db.add(item)
    
    # Calculate totals
    total_weight = sum((i.weight_per_unit or 0) * i.quantity for i in data.items)
    total_volume = sum((i.volume_per_unit or 0) * i.quantity for i in data.items)
    order.total_weight = total_weight
    order.total_volume = total_volume
    
    db.commit()
    db.refresh(order)
    
    return {"id": order.id, "order_no": order_no, "message": "订单创建成功"}


@router.patch("/{order_id}")
def update_order(order_id: int, data: OrderUpdate, db: Session = Depends(get_db)):
    """更新订单（状态变更等）。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(404, "订单不存在")
    
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(order, key, value)
    
    db.commit()
    return {"id": order.id, "order_no": order.order_no, "status": order.status.value, "message": "订单更新成功"}
