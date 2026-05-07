"""发票/账单 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

from ..models.invoice import InvoiceType, InvoiceStatus


class InvoiceLineCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=500)
    category: Optional[str] = Field(None, max_length=100)
    quantity: float = Field(1, gt=0)
    unit_price: float = Field(0, ge=0)
    amount: float = Field(0, ge=0)


class InvoiceLineResponse(BaseModel):
    id: int
    invoice_id: int
    description: str
    category: Optional[str] = None
    quantity: float
    unit_price: float
    amount: float

    model_config = ConfigDict(from_attributes=True)


class InvoiceBase(BaseModel):
    invoice_type: InvoiceType
    order_id: Optional[int] = Field(None, gt=0)
    customer_id: Optional[int] = Field(None, gt=0)
    vendor_id: Optional[int] = Field(None, gt=0)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    tax_rate: float = Field(0.06, ge=0, le=1)
    payment_terms: Optional[str] = Field(None, max_length=200)
    due_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)


class InvoiceCreate(InvoiceBase):
    lines: List[InvoiceLineCreate] = []


class InvoiceListResponse(BaseModel):
    """发票列表响应（不含明细行）。"""
    id: int
    invoice_no: str
    invoice_type: InvoiceType
    status: InvoiceStatus
    currency: str
    subtotal: float = 0
    tax_amount: float = 0
    total_amount: float = 0
    paid_amount: float = 0
    invoice_date: date
    due_date: Optional[date] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvoiceUpdate(BaseModel):
    status: Optional[InvoiceStatus] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    paid_amount: Optional[float] = None
    due_date: Optional[date] = None
    payment_terms: Optional[str] = None
    notes: Optional[str] = None


class InvoiceResponse(InvoiceBase):
    id: int
    invoice_no: str
    status: InvoiceStatus
    subtotal: float = 0
    tax_amount: float = 0
    total_amount: float = 0
    paid_amount: float = 0
    invoice_date: date
    due_date: Optional[date] = None
    payment_terms: Optional[str] = None
    bank_account: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    lines: List[InvoiceLineResponse] = []

    model_config = ConfigDict(from_attributes=True)


class PaymentRecord(BaseModel):
    """收付款记录。"""
    amount: float = Field(..., gt=0)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    payment_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=500)
