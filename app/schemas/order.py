"""订单管理 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

from ..models.order import OrderStatus, TransportMode, TradeTerm


class OrderItemCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=500)
    hs_code: Optional[str] = Field(None, max_length=10, pattern=r"^\d{4,10}$")
    quantity: int = Field(1, gt=0)
    unit: Optional[str] = "pcs"
    weight_per_unit: Optional[float] = Field(None, ge=0)
    volume_per_unit: Optional[float] = Field(None, ge=0)
    declared_value: Optional[float] = Field(None, ge=0)
    package_type: Optional[str] = None
    package_count: Optional[int] = Field(None, gt=0)


class OrderItemResponse(BaseModel):
    id: int
    order_id: int
    description: str
    hs_code: Optional[str] = None
    quantity: int
    unit: Optional[str] = None
    weight_per_unit: Optional[float] = None
    volume_per_unit: Optional[float] = None
    declared_value: Optional[float] = None
    package_type: Optional[str] = None
    package_count: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class OrderBase(BaseModel):
    shipper_id: Optional[int] = Field(None, gt=0)
    consignee_id: Optional[int] = Field(None, gt=0)
    notify_party: Optional[str] = Field(None, max_length=200)
    transport_mode: TransportMode
    trade_term: TradeTerm = TradeTerm.FOB
    port_of_loading: Optional[str] = Field(None, max_length=50)
    port_of_discharge: Optional[str] = Field(None, max_length=50)
    place_of_delivery: Optional[str] = Field(None, max_length=200)
    container_type: Optional[str] = Field(None, max_length=50)
    container_count: int = Field(1, gt=0)
    total_weight: Optional[float] = Field(None, ge=0)
    total_volume: Optional[float] = Field(None, ge=0)
    piece_count: Optional[int] = Field(None, gt=0)
    pickup_date: Optional[date] = None
    etd: Optional[datetime] = None
    eta: Optional[datetime] = None
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    remarks: Optional[str] = Field(None, max_length=2000)


class OrderCreate(OrderBase):
    items: List[OrderItemCreate] = []


class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    port_of_loading: Optional[str] = None
    port_of_discharge: Optional[str] = None
    place_of_delivery: Optional[str] = None
    container_type: Optional[str] = None
    container_count: Optional[int] = None
    total_weight: Optional[float] = None
    total_volume: Optional[float] = None
    piece_count: Optional[int] = None
    pickup_date: Optional[date] = None
    etd: Optional[datetime] = None
    eta: Optional[datetime] = None
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    booking_no: Optional[str] = None
    bl_no: Optional[str] = None
    customs_decl_no: Optional[str] = None
    total_freight: Optional[float] = None
    total_charges: Optional[float] = None
    sales_person_id: Optional[int] = None
    operator_id: Optional[int] = None
    remarks: Optional[str] = None


class OrderResponse(OrderBase):
    id: int
    order_no: str
    status: OrderStatus
    booking_no: Optional[str] = None
    bl_no: Optional[str] = None
    customs_decl_no: Optional[str] = None
    total_freight: float = 0
    total_charges: float = 0
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    sales_person_id: Optional[int] = None
    operator_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse] = []

    model_config = ConfigDict(from_attributes=True)


class OrderListResponse(BaseModel):
    """订单列表（轻量级，不含明细）。"""
    id: int
    order_no: str
    shipper_name: Optional[str] = None
    consignee_name: Optional[str] = None
    transport_mode: TransportMode
    trade_term: TradeTerm
    port_of_loading: Optional[str] = None
    port_of_discharge: Optional[str] = None
    status: OrderStatus
    etd: Optional[datetime] = None
    eta: Optional[datetime] = None
    currency: str
    total_freight: float = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
