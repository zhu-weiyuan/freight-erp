"""费用结算 API 路由。"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import date

from ..database import get_db
from ..models.invoice import Invoice, InvoiceLine, InvoiceType, InvoiceStatus
from pydantic import BaseModel


router = APIRouter()


class InvoiceLineCreate(BaseModel):
    description: str
    category: Optional[str] = None
    quantity: float = 1
    unit_price: float = 0
    currency: str = "USD"


class InvoiceCreate(BaseModel):
    invoice_type: InvoiceType
    order_id: Optional[int] = None
    customer_id: Optional[int] = None
    vendor_id: Optional[int] = None
    currency: str = "USD"
    tax_rate: float = 0.06
    due_date: Optional[date] = None
    payment_terms: Optional[str] = None
    lines: List[InvoiceLineCreate]
    notes: Optional[str] = None


class InvoiceUpdate(BaseModel):
    status: Optional[InvoiceStatus] = None
    paid_amount: Optional[float] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None


def generate_invoice_no(db: Session, invoice_type: InvoiceType) -> str:
    """Generate invoice number: AR/AP + YYYYMMDD + 4-digit sequence."""
    prefix = "AR" if invoice_type == InvoiceType.RECEIVABLE else "AP"
    today = date.today().strftime("%Y%m%d")
    last = db.query(Invoice).filter(
        Invoice.invoice_no.like(f"{prefix}{today}%"),
        Invoice.invoice_type == invoice_type,
    ).order_by(Invoice.id.desc()).first()
    seq = (int(last.invoice_no[-4:]) + 1) if last else 1
    return f"{prefix}{today}{seq:04d}"


@router.get("/")
def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    invoice_type: Optional[str] = None,
    status: Optional[str] = None,
    customer_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """账单列表。"""
    query = db.query(Invoice)
    
    if invoice_type:
        query = query.filter(Invoice.invoice_type == invoice_type)
    if status:
        query = query.filter(Invoice.status == status)
    if customer_id:
        query = query.filter(Invoice.customer_id == customer_id)
    
    total = query.count()
    invoices = query.order_by(Invoice.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "items": [
            {
                "id": i.id,
                "invoice_no": i.invoice_no,
                "invoice_type": i.invoice_type.value,
                "status": i.status.value,
                "customer_name": i.customer.name if i.customer else None,
                "currency": i.currency,
                "subtotal": i.subtotal,
                "tax_amount": i.tax_amount,
                "total_amount": i.total_amount,
                "paid_amount": i.paid_amount,
                "due_date": i.due_date.isoformat() if i.due_date else None,
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in invoices
        ],
    }


@router.get("/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    """账单详情。"""
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(404, "账单不存在")
    
    return {
        "id": invoice.id,
        "invoice_no": invoice.invoice_no,
        "invoice_type": invoice.invoice_type.value,
        "status": invoice.status.value,
        "order_id": invoice.order_id,
        "customer": {"id": invoice.customer.id, "name": invoice.customer.name} if invoice.customer else None,
        "currency": invoice.currency,
        "tax_rate": invoice.tax_rate,
        "subtotal": invoice.subtotal,
        "tax_amount": invoice.tax_amount,
        "total_amount": invoice.total_amount,
        "paid_amount": invoice.paid_amount,
        "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "payment_terms": invoice.payment_terms,
        "lines": [
            {
                "id": l.id,
                "description": l.description,
                "category": l.category,
                "quantity": l.quantity,
                "unit_price": l.unit_price,
                "amount": l.amount,
            }
            for l in invoice.lines
        ],
        "notes": invoice.notes,
    }


@router.post("/", status_code=201)
def create_invoice(data: InvoiceCreate, db: Session = Depends(get_db)):
    """创建账单。"""
    invoice_no = generate_invoice_no(db, data.invoice_type)
    
    # Calculate totals
    subtotal = sum(line.quantity * line.unit_price for line in data.lines)
    tax_amount = round(subtotal * data.tax_rate, 2)
    total_amount = round(subtotal + tax_amount, 2)
    
    invoice = Invoice(
        invoice_no=invoice_no,
        invoice_type=data.invoice_type,
        order_id=data.order_id,
        customer_id=data.customer_id,
        vendor_id=data.vendor_id,
        currency=data.currency,
        tax_rate=data.tax_rate,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=total_amount,
        due_date=data.due_date,
        payment_terms=data.payment_terms,
        notes=data.notes,
    )
    db.add(invoice)
    db.flush()
    
    # Add lines
    for line_data in data.lines:
        amount = round(line_data.quantity * line_data.unit_price, 2)
        line = InvoiceLine(
            invoice_id=invoice.id,
            description=line_data.description,
            category=line_data.category,
            quantity=line_data.quantity,
            unit_price=line_data.unit_price,
            amount=amount,
        )
        db.add(line)
    
    db.commit()
    return {"id": invoice.id, "invoice_no": invoice_no, "total_amount": total_amount, "message": "账单创建成功"}


@router.patch("/{invoice_id}")
def update_invoice(invoice_id: int, data: InvoiceUpdate, db: Session = Depends(get_db)):
    """更新账单（付款、状态等）。"""
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(404, "账单不存在")
    
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(invoice, key, value)
    
    # Auto-update status based on paid amount
    if data.paid_amount is not None:
        if invoice.paid_amount >= invoice.total_amount:
            invoice.status = InvoiceStatus.PAID
        elif invoice.paid_amount > 0:
            invoice.status = InvoiceStatus.PARTIALLY_PAID
    
    db.commit()
    return {"id": invoice.id, "invoice_no": invoice.invoice_no, "status": invoice.status.value, "message": "账单更新成功"}
