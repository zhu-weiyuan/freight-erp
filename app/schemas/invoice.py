"""发票/账单 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel

from ..models.invoice import InvoiceType, InvoiceStatus


class InvoiceLineCreate(BaseModel):
    description: str
    category: Optional[str] = None
    quantity: float = 1
    unit_price: float = 0
    amount: float = 0


class InvoiceLineResponse(BaseModel):
    id: int
    invoice_id: int
    description: str
    category: Optional[str] = None
    quantity: float
    unit_price: float
    amount: float

    class Config:
        from_attributes = True


class InvoiceBase(BaseModel):
    invoice_type: InvoiceType
    order_id: Optional[int] = None
    customer_id: Optional[int] = None
    vendor_id: Optional[int] = None
    currency: str = "USD"
    tax_rate: float = 0.06
    payment_terms: Optional[str] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None


class InvoiceCreate(InvoiceBase):
    lines: List[InvoiceLineCreate] = []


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

    class Config:
        from_attributes = True


class PaymentRecord(BaseModel):
    """收付款记录。"""
    amount: float
    currency: str = "USD"
    payment_date: Optional[date] = None
    notes: Optional[str] = None
