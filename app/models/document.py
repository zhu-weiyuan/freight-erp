"""单证管理模型（提单、报关单等）。"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Date, Text, Enum as SAEnum
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class DocumentType(str, enum.Enum):
    BILL_OF_LADING = "bill_of_lading"        # 提单 (B/L)
    CUSTOMS_DECLARATION = "customs_declaration"  # 报关单
    COMMERCIAL_INVOICE = "commercial_invoice"  # 商业发票
    PACKING_LIST = "packing_list"            # 装箱单
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"  # 原产地证
    INSURANCE_CERTIFICATE = "insurance_certificate"  # 保险单
    MATE_RECEIPT = "mate_receipt"            # 大副收据
    DELIVERY_ORDER = "delivery_order"        # 提货单 (D/O)
    OTHER = "other"                          # 其他


class DocumentStatus(str, enum.Enum):
    DRAFT = "draft"              # 草稿
    GENERATED = "generated"      # 已生成
    CONFIRMED = "confirmed"      # 已确认
    ARCHIVED = "archived"        # 已归档
    VOID = "void"                # 作废


class Document(Base):
    """单证主表。"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    doc_no = Column(String(50), unique=True, nullable=False, index=True)  # 单证编号

    doc_type = Column(SAEnum(DocumentType), nullable=False, index=True)
    status = Column(SAEnum(DocumentStatus), default=DocumentStatus.DRAFT, index=True)

    # Related entities
    order_id = Column(Integer, ForeignKey("orders.id"))
    
    # Document metadata
    title = Column(String(200))                       # 单证标题
    reference_no = Column(String(100))                # 外部参考号（如船公司提单号）
    
    # Party info (can be overridden from order)
    shipper_name = Column(String(200))                # 发货人名称
    shipper_address = Column(Text)                    # 发货人地址
    consignee_name = Column(String(200))              # 收货人名称
    consignee_address = Column(Text)                  # 收货人地址
    notify_party_name = Column(String(200))           # 通知方名称
    notify_party_address = Column(Text)               # 通知方地址

    # Route info
    port_of_loading = Column(String(100))             # 装货港
    port_of_discharge = Column(String(100))           # 卸货港
    place_of_delivery = Column(String(100))           # 交货地
    
    # Vessel info
    vessel_name = Column(String(100))                 # 船名/航班号
    voyage_no = Column(String(50))                    # 航次号

    # Container/Cargo summary
    container_no = Column(String(100))                # 箱号
    seal_no = Column(String(50))                      # 封条号
    cargo_description = Column(Text)                  # 货物描述
    total_pieces = Column(Integer)                    # 总件数
    total_weight = Column(Float)                      # 总重量 (kg)
    total_volume = Column(Float)                      # 总体积 (CBM)

    # Dates
    issue_date = Column(Date)                         # 签发日期
    place_of_issue = Column(String(100))              # 签发地点
    
    # Storage
    pdf_path = Column(String(500))                    # PDF文件路径
    pdf_generated_at = Column(DateTime)               # PDF生成时间
    
    # Customs specific fields
    hs_code = Column(String(20))                      # HS编码（报关用）
    declared_value = Column(Float)                    # 申报价值（报关用）
    trade_country = Column(String(100))               # 贸易国别
    customs_broker = Column(String(100))              # 报关行

    # Audit
    created_by = Column(Integer, ForeignKey("users.id"))
    confirmed_by = Column(Integer, ForeignKey("users.id"))
    archived_by = Column(Integer, ForeignKey("users.id"))
    archived_at = Column(DateTime)                    # 归档时间

    notes = Column(Text)
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    order = relationship("Order")


class DocumentAttachment(Base):
    """单证附件（扫描件、补充材料）。"""
    __tablename__ = "document_attachments"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    
    filename = Column(String(200), nullable=False)     # 文件名
    file_path = Column(String(500), nullable=False)    # 文件路径
    file_type = Column(String(50))                     # 文件类型: pdf/jpg/png/etc
    file_size = Column(Integer)                        # 文件大小 (bytes)
    description = Column(Text)                         # 描述

    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document")


class DocumentVersion(Base):
    """单证版本历史。"""
    __tablename__ = "document_versions"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    
    version_no = Column(Integer, default=1)            # 版本号
    pdf_path = Column(String(500))                     # PDF文件路径
    change_reason = Column(Text)                       # 变更原因
    
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document")
