"""费用模板模型 — 预设常用费用项，简化发票创建。"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean, Enum as SAEnum, ForeignKey

from ..database import Base
import enum


class ChargeCategory(str, enum.Enum):
    OCEAN_FREIGHT = "ocean_freight"      # 海运费
    AIR_FREIGHT = "air_freight"          # 空运费
    THC = "thc"                          # 码头操作费(THC)
    DOCUMENTATION = "documentation"      # 文件费
    CUSTOMS_CLEARANCE = "customs_clearance"  # 报关费
    PICKUP_DELIVERY = "pickup_delivery"  # 提送货费
    INLAND_HAULAGE = "inland_haulage"    # 内陆运输
    INSURANCE = "insurance"              # 保险费
    WAREHOUSE = "warehouse"              # 仓储费
    CYL_SEAL = "cyl_seal"               # 封条费
    VANNING = "vanning"                 # 装箱费
    DEMANIFEST = "demanifest"           # 做箱费
    AMENDMENT = "amendment"             # 改单费
    DEMURRAGE = "demurrage"             # 滞箱费
    DETENTION = "detention"             # 滞港费
    OTHER = "other"                     # 其他费用


class ChargeUnit(str, enum.Enum):
    PER_CONTAINER = "per_container"   # 按集装箱
    PER_TON = "per_ton"              # 按吨
    PER_CBM = "per_cbm"              # 按立方米
    PER_PKG = "per_pkg"              # 按件
    FLAT = "flat"                    # 固定费用


class ChargeTemplate(Base):
    """费用模板 — 预设常用费用项。"""
    __tablename__ = "charge_templates"

    id = Column(Integer, primary_key=True, index=True)
    
    # 基本信息
    name = Column(String(100), nullable=False)           # 模板名称，如 "上海-美西标准报价"
    description = Column(Text)                           # 描述
    
    # 费用分类
    category = Column(SAEnum(ChargeCategory), nullable=False, index=True)
    
    # 计价方式
    unit = Column(SAEnum(ChargeUnit), default=ChargeUnit.FLAT, nullable=False)  # 计费单位
    unit_price = Column(Float, nullable=False)          # 单价
    currency = Column(String(10), default="USD")        # 币种
    
    # 适用条件
    transport_mode = Column(String(20))                 # 运输方式: sea/air/rail/truck
    origin_port = Column(String(100))                   # 起运港
    destination_port = Column(String(100))              # 目的港
    
    # 发票关联
    invoice_type = Column(String(20), nullable=False)   # receivable / payable（应收/应付）
    
    # 元信息
    is_active = Column(Boolean, default=True)           # 是否启用
    created_by = Column(Integer)                        # 创建人ID
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
