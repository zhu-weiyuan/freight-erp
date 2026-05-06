"""费用结算路由。"""
import uuid
from datetime import datetime, date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.invoice import Invoice, InvoiceLine
from ...schemas.invoice import (
    InvoiceCreate, InvoiceUpdate, InvoiceResponse, InvoiceListResponse,
    InvoiceLineCreate, InvoiceLineResponse,
    PaymentRecord,
)
from ...core.security import get_current_user
from ...core.permissions import require_permission
from ...core.tenant import tenant_aware_query, inject_tenant_on_create
from ...models.user import User

router = APIRouter()


def _generate_invoice_no(invoice_type: str) -> str:
    """生成发票号: AR/AP + YYYYMMDD + 6位随机数。"""
    prefix = "AR" if invoice_type == "receivable" else "AP"
    date_str = datetime.utcnow().strftime("%Y%m%d")
    rand_str = uuid.uuid4().hex[:6].upper()
    return f"{prefix}{date_str}{rand_str}"


@router.get("/", response_model=dict)
def list_invoices(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    invoice_type: Optional[str] = None,
    status: Optional[str] = None,
    customer_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("invoices:read")),
):
    """发票列表（分页 + 筛选）。"""
    q = tenant_aware_query(db, Invoice)
    if invoice_type:
        q = q.filter(Invoice.invoice_type == invoice_type)
    if status:
        q = q.filter(Invoice.status == status)
    if customer_id:
        q = q.filter(Invoice.customer_id == customer_id)
    total = q.count()
    items = q.order_by(Invoice.created_at.desc()).offset(skip).limit(limit).all()
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [InvoiceListResponse.model_validate(i) for i in items],
    }


@router.post("/", response_model=InvoiceResponse)
def create_invoice(
    data: InvoiceCreate,
    current_user: User = Depends(require_permission("invoices:create")),
    db: Session = Depends(get_db),
):
    """创建发票。"""
    invoice_no = _generate_invoice_no(data.invoice_type.value)
    # Calculate totals from lines
    subtotal = sum(line.amount or (line.quantity * line.unit_price) for line in data.lines)
    tax_amount = round(subtotal * data.tax_rate, 2)
    total_amount = round(subtotal + tax_amount, 2)

    invoice_data = data.model_dump(exclude={"lines"})
    invoice_data.update({
        "invoice_no": invoice_no,
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "created_by": current_user.id,
        "invoice_date": date.today(),
    })
    invoice = Invoice(**invoice_data)
    inject_tenant_on_create(invoice)
    db.add(invoice)
    db.flush()
    for line_in in data.lines:
        amount = line_in.amount or (line_in.quantity * line_in.unit_price)
        line_data = line_in.model_dump(exclude={"amount"})
        line_data["amount"] = amount
        line = InvoiceLine(invoice_id=invoice.id, **line_data)
        db.add(line)
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("invoices:read"))):
    """获取发票详情。"""
    invoice = tenant_aware_query(db, Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    return invoice


@router.put("/{invoice_id}", response_model=InvoiceResponse)
def update_invoice(invoice_id: int, data: InvoiceUpdate, db: Session = Depends(get_db), _user: User = Depends(require_permission("invoices:update"))):
    """更新发票。"""
    invoice = tenant_aware_query(db, Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(invoice, field, value)
    db.commit()
    db.refresh(invoice)
    return invoice


@router.post("/{invoice_id}/payment", response_model=InvoiceResponse)
def record_payment(
    invoice_id: int,
    payment: PaymentRecord,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("invoices:update")),
):
    """记录付款。"""
    invoice = tenant_aware_query(db, Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    invoice.paid_amount = (invoice.paid_amount or 0) + payment.amount
    if invoice.paid_amount >= invoice.total_amount:
        invoice.status = "paid"
    elif invoice.paid_amount > 0:
        invoice.status = "partially_paid"
    db.commit()
    db.refresh(invoice)
    return invoice


@router.post("/{invoice_id}/issue", response_model=InvoiceResponse)
def issue_invoice(invoice_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("invoices:create"))):
    """开具发票（状态从 draft → issued）。"""
    invoice = tenant_aware_query(db, Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    if invoice.status != "draft":
        raise HTTPException(status_code=400, detail="只有草稿状态的发票可以开具")
    invoice.status = "issued"
    db.commit()
    db.refresh(invoice)
    return invoice
