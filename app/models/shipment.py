"""货运与船期管理模型。"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Date, Text, Enum as SAEnum
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class ShipmentStatus(str, enum.Enum):
    SCHEDULED = "scheduled"       # 计划中
    BOOKING_CONFIRMED = "booking_confirmed"  # 订舱确认
    CUT_OFF = "cut_off"           # 截关
    LOADED = "loaded"             # 已装船
    DEPARTED = "departed"         # 已离港
    ARRIVED = "arrived"           # 已到港
    UNLOADED = "unloaded"         # 已卸船
    COMPLETED = "completed"       # 已完成


class VesselSchedule(Base):
    """船期/航班表。"""
    __tablename__ = "vessel_schedules"

    id = Column(Integer, primary_key=True, index=True)
    
    # Carrier info
    carrier = Column(String(100), nullable=False, index=True)     # 船公司/航空公司
    service = Column(String(100))                                  # 航线服务名
    
    # Vessel/flight info
    vessel_name = Column(String(100))                              # 船名/航班号
    voyage_no = Column(String(50))                                 # 航次号
    
    # Route
    port_of_loading = Column(String(100))
    port_of_discharge = Column(String(100))
    
    # Schedule
    departure_date = Column(Date)                                  # 离港日期
    arrival_date = Column(Date)                                    # 到港日期
    cut_off_date = Column(DateTime)                                # 截关时间
    si_cutoff = Column(DateTime)                                   # 截单时间 (SI Cut-off)
    
    # Capacity
    total_teu = Column(Integer)                                    # 总舱位 (TEU)
    available_teu = Column(Integer)                                # 可用舱位
    
    # Status
    status = Column(String(20), default="active")                  # active/cancelled/delayed
    
    remarks = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Shipment(Base):
    """货运跟踪记录。"""
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, index=True)
    shipment_no = Column(String(50), unique=True, nullable=False, index=True)
    
    order_id = Column(Integer, ForeignKey("orders.id"))
    schedule_id = Column(Integer, ForeignKey("vessel_schedules.id"))
    
    # Container tracking
    container_no = Column(String(50))                              # 箱号
    seal_no = Column(String(50))                                   # 封条号
    
    status = Column(SAEnum(ShipmentStatus), default=ShipmentStatus.SCHEDULED, index=True)
    
    # Milestones
    booking_confirmed_at = Column(DateTime)                        # 订舱确认时间
    cut_off_at = Column(DateTime)                                  # 截关时间
    loaded_at = Column(DateTime)                                   # 装船时间
    departed_at = Column(DateTime)                                 # 离港时间
    arrived_at = Column(DateTime)                                  # 到港时间
    unloaded_at = Column(DateTime)                                 # 卸船时间
    
    # Tracking events (JSON stored as text for simplicity)
    tracking_events = Column(Text)                                 # [{"time": "...", "location": "...", "event": "..."}]
    
    remarks = Column(Text)
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    order = relationship("Order", back_populates="shipments")
    schedule = relationship("VesselSchedule")
