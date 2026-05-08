"""货运跟踪路由。"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...core.permissions import require_permission
from ...core.tenant import tenant_aware_query, inject_tenant_on_create
from ...models.user import User
from ...models.shipment import Shipment, VesselSchedule
from ...schemas.shipment import (
    ShipmentCreate, ShipmentUpdate, ShipmentResponse,
    VesselScheduleCreate, VesselScheduleUpdate, VesselScheduleResponse,
)

router = APIRouter()


def _generate_shipment_no() -> str:
    date_str = datetime.utcnow().strftime("%Y%m%d")
    rand_str = uuid.uuid4().hex[:6].upper()
    return f"SH{date_str}{rand_str}"


# --- Vessel Schedules ---

@router.get("/schedules", response_model=dict)
def list_schedules(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    carrier: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("shipments:read")),
):
    """船期列表。"""
    q = tenant_aware_query(db, VesselSchedule)
    if carrier:
        q = q.filter(VesselSchedule.carrier.ilike(f"%{carrier}%"))
    if status:
        q = q.filter(VesselSchedule.status == status)
    total = q.count()
    items = q.order_by(VesselSchedule.departure_date.desc()).offset(skip).limit(limit).all()
    return {"total": total, "skip": skip, "limit": limit, "items": [VesselScheduleResponse.model_validate(s).model_dump() for s in items]}


@router.post("/schedules", response_model=VesselScheduleResponse)
def create_schedule(data: VesselScheduleCreate, db: Session = Depends(get_db), _user: User = Depends(require_permission("shipments:update"))):
    """添加船期。"""
    schedule = VesselSchedule(**data.model_dump())
    inject_tenant_on_create(schedule)
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.put("/schedules/{schedule_id}", response_model=VesselScheduleResponse)
def update_schedule(schedule_id: int, data: VesselScheduleUpdate, db: Session = Depends(get_db), _user: User = Depends(require_permission("shipments:update"))):
    """更新船期。"""
    schedule = tenant_aware_query(db, VesselSchedule).filter(VesselSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="船期不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(schedule, field, value)
    db.commit()
    db.refresh(schedule)
    return schedule


# --- Shipments ---

@router.get("/", response_model=dict)
def list_shipments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    order_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("shipments:read")),
):
    """货运跟踪列表。"""
    q = tenant_aware_query(db, Shipment)
    if order_id:
        q = q.filter(Shipment.order_id == order_id)
    if status:
        q = q.filter(Shipment.status == status)
    total = q.count()
    items = q.order_by(Shipment.created_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "skip": skip, "limit": limit, "items": [ShipmentResponse.model_validate(s).model_dump() for s in items]}


@router.post("/", response_model=ShipmentResponse)
def create_shipment(data: ShipmentCreate, db: Session = Depends(get_db), _user: User = Depends(require_permission("shipments:update"))):
    """创建货运跟踪。"""
    shipment_no = _generate_shipment_no()
    shipment = Shipment(shipment_no=shipment_no, **data.model_dump())
    inject_tenant_on_create(shipment)
    db.add(shipment)
    db.commit()
    db.refresh(shipment)
    return shipment


@router.put("/{shipment_id}", response_model=ShipmentResponse)
def update_shipment(shipment_id: int, data: ShipmentUpdate, db: Session = Depends(get_db), _user: User = Depends(require_permission("shipments:update"))):
    """更新货运跟踪。"""
    shipment = tenant_aware_query(db, Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="货运记录不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(shipment, field, value)
    db.commit()
    db.refresh(shipment)
    return shipment


@router.get("/{shipment_id}", response_model=ShipmentResponse)
def get_shipment(shipment_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("shipments:read"))):
    """获取货运跟踪详情。"""
    shipment = tenant_aware_query(db, Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="货运记录不存在")
    return shipment
