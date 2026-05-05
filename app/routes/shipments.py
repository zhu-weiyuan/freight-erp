"""货运跟踪 API 路由。"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, date

from ..database import get_db
from ..models.shipment import Shipment, ShipmentStatus, VesselSchedule
from pydantic import BaseModel


router = APIRouter()


class VesselScheduleCreate(BaseModel):
    carrier: str
    service: Optional[str] = None
    vessel_name: Optional[str] = None
    voyage_no: Optional[str] = None
    port_of_loading: str
    port_of_discharge: str
    departure_date: date
    arrival_date: date
    cut_off_date: Optional[datetime] = None
    si_cutoff: Optional[datetime] = None
    total_teu: Optional[int] = None
    available_teu: Optional[int] = None


class ShipmentUpdate(BaseModel):
    status: Optional[ShipmentStatus] = None
    container_no: Optional[str] = None
    seal_no: Optional[str] = None
    remarks: Optional[str] = None


@router.get("/schedules/")
def list_schedules(
    carrier: Optional[str] = None,
    port: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """船期列表。"""
    query = db.query(VesselSchedule).filter(VesselSchedule.status == "active")
    if carrier:
        query = query.filter(VesselSchedule.carrier.ilike(f"%{carrier}%"))
    if port:
        query = query.filter(
            VesselSchedule.port_of_loading.ilike(f"%{port}%") |
            VesselSchedule.port_of_discharge.ilike(f"%{port}%")
        )
    
    schedules = query.order_by(VesselSchedule.departure_date.desc()).all()
    return [
        {
            "id": s.id,
            "carrier": s.carrier,
            "service": s.service,
            "vessel_name": s.vessel_name,
            "voyage_no": s.voyage_no,
            "port_of_loading": s.port_of_loading,
            "port_of_discharge": s.port_of_discharge,
            "departure_date": s.departure_date.isoformat() if s.departure_date else None,
            "arrival_date": s.arrival_date.isoformat() if s.arrival_date else None,
            "cut_off_date": s.cut_off_date.isoformat() if s.cut_off_date else None,
            "available_teu": s.available_teu,
        }
        for s in schedules
    ]


@router.post("/schedules/", status_code=201)
def create_schedule(data: VesselScheduleCreate, db: Session = Depends(get_db)):
    """添加船期。"""
    schedule = VesselSchedule(**data.model_dump())
    db.add(schedule)
    db.commit()
    return {"id": schedule.id, "message": "船期添加成功"}


@router.get("/")
def list_shipments(
    order_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """货运跟踪列表。"""
    query = db.query(Shipment)
    if order_id:
        query = query.filter(Shipment.order_id == order_id)
    if status:
        query = query.filter(Shipment.status == status)
    
    shipments = query.order_by(Shipment.created_at.desc()).all()
    return [
        {
            "id": s.id,
            "shipment_no": s.shipment_no,
            "order_id": s.order_id,
            "order_no": s.order.order_no if s.order else None,
            "status": s.status.value,
            "container_no": s.container_no,
            "seal_no": s.seal_no,
            "departed_at": s.departed_at.isoformat() if s.departed_at else None,
            "arrived_at": s.arrived_at.isoformat() if s.arrived_at else None,
        }
        for s in shipments
    ]


@router.patch("/{shipment_id}")
def update_shipment(shipment_id: int, data: ShipmentUpdate, db: Session = Depends(get_db)):
    """更新货运状态。"""
    shipment = db.query(Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(404, "货运记录不存在")
    
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(shipment, key, value)
    
    # Auto-set timestamps based on status
    now = datetime.utcnow()
    if data.status == ShipmentStatus.BOOKING_CONFIRMED:
        shipment.booking_confirmed_at = now
    elif data.status == ShipmentStatus.CUT_OFF:
        shipment.cut_off_at = now
    elif data.status == ShipmentStatus.LOADED:
        shipment.loaded_at = now
    elif data.status == ShipmentStatus.DEPARTED:
        shipment.departed_at = now
    elif data.status == ShipmentStatus.ARRIVED:
        shipment.arrived_at = now
    elif data.status == ShipmentStatus.UNLOADED:
        shipment.unloaded_at = now
    
    db.commit()
    return {"id": shipment.id, "status": shipment.status.value, "message": "货运状态更新成功"}
