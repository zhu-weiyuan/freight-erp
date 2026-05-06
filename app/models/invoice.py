"""发票/账单模型。"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Date, Text, Enum as SAEnum
from sqlalchemy.orm import relationship

from ..database import Base
import enum


class InvoiceType(str, enum.Enum):
    RECEIVABLE = "receivable"   # 应收（向客户收费）
    PAYABLE = "payable"         # 应付（向供应商付款）


class InvoiceStatus(str, enum.Enum):
    DRAFT = "draft"             # 草稿
    ISSUED = "issued"           # 已开具
    PARTIALLY_PAID = "partially_paid"  # 部分支付
    PAID = "paid"               # 已付清
    OVERDUE = "overdue"         # 逾期
    CANCELLED = "cancelled"     # 已取消


class Invoice(Base):
    """发票/账单。"""
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    invoice_no = Column(String(50), unique=True, nullable=False, index=True)  # 发票号
    
    invoice_type = Column(SAEnum(InvoiceType), nullable=False)
    status = Column(SAEnum(InvoiceStatus), default=InvoiceStatus.DRAFT, index=True)
    
    # Related entities
    order_id = Column(Integer, ForeignKey("orders.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"))
    vendor_id = Column(Integer, ForeignKey("customers.id"))  # 供应商（也是客户表中的一个条目）
    
    # Financial
    currency = Column(String(10), default="USD")
    tax_rate = Column(Float, default=0.06)          # 税率
    subtotal = Column(Float, default=0)             # 小计
    tax_amount = Column(Float, default=0)           # 税额
    total_amount = Column(Float, default=0)         # 总金额
    paid_amount = Column(Float, default=0)          # 已付金额
    
    # Dates
    invoice_date = Column(Date, default=date.today) # 开票日期
    due_date = Column(Date)                         # 到期日期
    
    # Payment info
    payment_terms = Column(String(50))              # 付款条款: T/T 30 days, etc.
    bank_account = Column(String(200))              # 收款/付款账户
    
    notes = Column(Text)
    created_by = Column(Integer, ForeignKey("users.id"))
    
    # Tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    lines = relationship("InvoiceLine", back_populates="invoice", cascade="all, delete-orphan")
    order = relationship("Order")
    customer = relationship("Customer", foreign_keys=[customer_id])


class InvoiceLine(Base):
    """发票行项目。"""
    __tablename__ = "invoice_lines"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False)
    
    description = Column(String(200), nullable=False)  # 费用描述
    category = Column(String(50))                       # 费用类别
    quantity = Column(Float, default=1)
    unit_price = Column(Float, default=0)
    amount = Column(Float, default=0)                   # 金额 = quantity * unit_price
    
    # Common freight charge categories
    CHARGE_CATEGORIES = {
        "ocean_freight": "海运费",
        "air_freight": "空运费",
        "thc": "码头操作费(THC)",
        "documentation": "文件费",
        "customs_clearance": "报关费",
        "customs_broker": "报关税",
        "pickup_delivery": "提送货费",
        "inland_haulage": "内陆运输",
        "insurance": "保险费",
        "warehouse": "仓储费",
        "cyl_seal": "封条费",
        "vanning": "装箱费",
        "demanifest": "做箱费",
        "amendment": "改单费",
        "demurrage": "滞箱费",
        "detention": "滞港费",
        "other": "其他费用",
    }

    invoice = relationship("Invoice", back_populates="lines")
