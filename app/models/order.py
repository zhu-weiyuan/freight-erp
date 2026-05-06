"""订单管理模型。"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, Enum as SAEnum, Date
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class OrderStatus(str, enum.Enum):
    PENDING = "pending"              # 待处理
    BOOKING = "booking"              # 订舱中
    BOOKED = "booked"                # 已订舱
    PICKUP_SCHEDULED = "pickup_scheduled"   # 拖车已安排
    CUSTOMS_DECLARED = "customs_declared"   # 已报关
    LOADED = "loaded"                # 已装船/装机
    IN_TRANSIT = "in_transit"        # 运输中
    ARRIVED = "arrived"              # 已到港
    CUSTOMS_CLEARED = "customs_cleared"    # 已清关
    DELIVERING = "delivering"        # 派送中
    COMPLETED = "completed"          # 已完成
    CANCELLED = "cancelled"          # 已取消


class TransportMode(str, enum.Enum):
    SEA = "sea"           # 海运
    AIR = "air"           # 空运
    RAIL = "rail"         # 铁路
    TRUCK = "truck"       # 陆运
    MULTIMODAL = "multimodal"  # 多式联运


class TradeTerm(str, enum.Enum):
    EXW = "EXW"
    FOB = "FOB"
    CIF = "CIF"
    CFR = "CFR"
    DDP = "DDP"
    DAP = "DAP"
    FCA = "FCA"
    CPT = "CPT"
    CIP = "CIP"


class Order(Base):
    """订单主表。"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(50), unique=True, nullable=False, index=True)  # 订单号（自动生成）
    
    # Parties
    shipper_id = Column(Integer, ForeignKey("customers.id"))
    consignee_id = Column(Integer, ForeignKey("customers.id"))
    notify_party = Column(Text)  # 通知方
    
    # Cargo info
    transport_mode = Column(SAEnum(TransportMode), nullable=False)
    trade_term = Column(SAEnum(TradeTerm), default=TradeTerm.FOB)
    
    # Route
    port_of_loading = Column(String(100))   # 装货港
    port_of_discharge = Column(String(100)) # 卸货港
    place_of_delivery = Column(String(100)) # 交货地
    
    # Container info
    container_type = Column(String(50))      # 箱型: 20GP/40GP/40HQ/45HQ/etc
    container_count = Column(Integer, default=1)
    total_weight = Column(Float)             # 总重量 (kg)
    total_volume = Column(Float)             # 总体积 (CBM)
    piece_count = Column(Integer)            # 件数
    
    # Dates
    pickup_date = Column(Date)              # 提货日期
    etd = Column(DateTime)                  # 预计离港时间 Estimated Time of Departure
    eta = Column(DateTime)                  # 预计到港时间 Estimated Time of Arrival
    actual_departure = Column(DateTime)     # 实际离港时间
    actual_arrival = Column(DateTime)       # 实际到港时间
    
    # Status
    status = Column(SAEnum(OrderStatus), default=OrderStatus.PENDING, index=True)
    
    # References
    booking_no = Column(String(100))        # 订舱号
    bl_no = Column(String(100))             # 提单号
    customs_decl_no = Column(String(100))   # 报关单号
    
    # Financials
    currency = Column(String(10), default="USD")
    total_freight = Column(Float, default=0)      # 总运费
    total_charges = Column(Float, default=0)      # 总杂费
    
    # Internal
    sales_person_id = Column(Integer, ForeignKey("users.id"))  # 销售人员
    operator_id = Column(Integer, ForeignKey("users.id"))       # 操作人员
    
    remarks = Column(Text)
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    shipper = relationship("Customer", foreign_keys=[shipper_id], back_populates="orders_as_shipper")
    consignee = relationship("Customer", foreign_keys=[consignee_id], back_populates="orders_as_consignee")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    shipments = relationship("Shipment", back_populates="order")


class OrderItem(Base):
    """订单项（货物明细）。"""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    
    description = Column(Text, nullable=False)     # 货物描述
    hs_code = Column(String(20))                   # HS 编码
    quantity = Column(Integer, default=1)          # 数量
    unit = Column(String(20))                      # 单位
    weight_per_unit = Column(Float)                # 单重 (kg)
    volume_per_unit = Column(Float)                # 单体积 (CBM)
    declared_value = Column(Float)                 # 申报价值
    
    # Packaging
    package_type = Column(String(50))              # 包装类型: carton/pallet/bulk/etc
    package_count = Column(Integer)                # 包装件数

    order = relationship("Order", back_populates="items")
