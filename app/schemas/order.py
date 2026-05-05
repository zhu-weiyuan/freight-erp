"""订单管理 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field

from ..models.order import OrderStatus, TransportMode, TradeTerm


class OrderItemCreate(BaseModel):
    description: str
    hs_code: Optional[str] = None
    quantity: int = 1
    unit: Optional[str] = "pcs"
    weight_per_unit: Optional[float] = None
    volume_per_unit: Optional[float] = None
    declared_value: Optional[float] = None
    package_type: Optional[str] = None
    package_count: Optional[int] = None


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

    class Config:
        from_attributes = True


class OrderBase(BaseModel):
    shipper_id: Optional[int] = None
    consignee_id: Optional[int] = None
    notify_party: Optional[str] = None
    transport_mode: TransportMode
    trade_term: TradeTerm = TradeTerm.FOB
    port_of_loading: Optional[str] = None
    port_of_discharge: Optional[str] = None
    place_of_delivery: Optional[str] = None
    container_type: Optional[str] = None
    container_count: int = 1
    total_weight: Optional[float] = None
    total_volume: Optional[float] = None
    piece_count: Optional[int] = None
    pickup_date: Optional[date] = None
    etd: Optional[datetime] = None
    eta: Optional[datetime] = None
    currency: str = "USD"
    remarks: Optional[str] = None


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

    class Config:
        from_attributes = True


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

    class Config:
        from_attributes = True
