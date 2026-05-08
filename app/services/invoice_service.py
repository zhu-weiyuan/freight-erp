"""费用结算业务逻辑。"""
import uuid
from datetime import datetime, date
from sqlalchemy.orm import Session

from ..models.invoice import Invoice, InvoiceLine, InvoiceType, InvoiceStatus


class InvoiceService:
    def __init__(self, db: Session):
        self.db = db

    def generate_invoice_no(self, invoice_type: InvoiceType) -> str:
        prefix = "AR" if invoice_type == InvoiceType.RECEIVABLE else "AP"
        date_str = datetime.utcnow().strftime("%Y%m%d")
        rand_str = uuid.uuid4().hex[:6].upper()
        return f"{prefix}{date_str}{rand_str}"

    def create_invoice(self, data: dict, lines: list[dict], created_by: int) -> Invoice:
        invoice_no = self.generate_invoice_no(data["invoice_type"])
        subtotal = sum(l.get("amount", l.get("quantity", 1) * l.get("unit_price", 0)) for l in lines)
        tax_amount = round(subtotal * data.get("tax_rate", 0.06), 2)
        total_amount = round(subtotal + tax_amount, 2)

        invoice_data = {k: v for k, v in data.items() if k != "lines"}
        invoice_data.update({
            "invoice_no": invoice_no,
            "subtotal": subtotal,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
            "created_by": created_by,
            "invoice_date": date.today(),
        })
        invoice = Invoice(**invoice_data)
        self.db.add(invoice)
        self.db.flush()
        for l in lines:
            amount = l.get("amount", l.get("quantity", 1) * l.get("unit_price", 0))
            line = InvoiceLine(invoice_id=invoice.id, **l, amount=amount)
            self.db.add(line)
        self.db.commit()
        self.db.refresh(invoice)
        return invoice

    def record_payment(self, invoice_id: int, amount: float) -> Invoice:
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"发票 {invoice_id} 不存在")
        invoice.paid_amount = (invoice.paid_amount or 0) + amount
        if invoice.paid_amount >= invoice.total_amount:
            invoice.status = InvoiceStatus.PAID
        elif invoice.paid_amount > 0:
            invoice.status = InvoiceStatus.PARTIALLY_PAID
        self.db.commit()
        self.db.refresh(invoice)
        # Fire notification for new invoice (best-effort, non-blocking)
        try:
            from ..core.notifications import notify_invoice_created_sync
            notify_invoice_created_sync(
                invoice.invoice_no, invoice.total_amount,
                getattr(invoice, 'currency', 'USD'), created_by
            )
        except Exception:
            pass  # Notification is best-effort
        return invoice

    def check_overdue(self):
        """检查逾期发票并更新状态。"""
        today = date.today()
        overdue = (
            self.db.query(Invoice)
            .filter(
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
                Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
                Invoice.due_date < today,
            )
            .all()
        )
        notified = 0
        for inv in overdue:
            inv.status = InvoiceStatus.OVERDUE
            days_overdue = (today - inv.due_date).days if inv.due_date else 0
            try:
                from ..core.notification_bridge import notify_overdue_invoice_bridged
                notify_overdue_invoice_bridged(
                    inv.invoice_no, inv.total_amount,
                    getattr(inv, 'currency', 'USD'), days_overdue,
                    None, getattr(inv, 'tenant_id', None)
                )
                notified += 1
            except Exception:
                pass  # Best-effort
        self.db.commit()
        return len(overdue)
