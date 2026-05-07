"""货运跟踪 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict

from ..models.shipment import ShipmentStatus


class VesselScheduleBase(BaseModel):
    carrier: str
    service: Optional[str] = None
    vessel_name: Optional[str] = None
    voyage_no: Optional[str] = None
    port_of_loading: Optional[str] = None
    port_of_discharge: Optional[str] = None
    departure_date: Optional[date] = None
    arrival_date: Optional[date] = None
    cut_off_date: Optional[datetime] = None
    si_cutoff: Optional[datetime] = None
    total_teu: Optional[int] = None
    available_teu: Optional[int] = None
    status: str = "active"
    remarks: Optional[str] = None


class VesselScheduleCreate(VesselScheduleBase):
    pass


class VesselScheduleUpdate(BaseModel):
    departure_date: Optional[date] = None
    arrival_date: Optional[date] = None
    cut_off_date: Optional[datetime] = None
    si_cutoff: Optional[datetime] = None
    available_teu: Optional[int] = None
    status: Optional[str] = None
    remarks: Optional[str] = None


class VesselScheduleResponse(VesselScheduleBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ShipmentCreate(BaseModel):
    order_id: int
    schedule_id: Optional[int] = None
    container_no: Optional[str] = None
    seal_no: Optional[str] = None
    remarks: Optional[str] = None


class ShipmentUpdate(BaseModel):
    status: Optional[ShipmentStatus] = None
    container_no: Optional[str] = None
    seal_no: Optional[str] = None
    booking_confirmed_at: Optional[datetime] = None
    cut_off_at: Optional[datetime] = None
    loaded_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    unloaded_at: Optional[datetime] = None
    remarks: Optional[str] = None


class ShipmentResponse(BaseModel):
    id: int
    shipment_no: str
    order_id: int
    schedule_id: Optional[int] = None
    container_no: Optional[str] = None
    seal_no: Optional[str] = None
    status: ShipmentStatus
    booking_confirmed_at: Optional[datetime] = None
    cut_off_at: Optional[datetime] = None
    loaded_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    unloaded_at: Optional[datetime] = None
    remarks: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
