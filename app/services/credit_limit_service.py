"""信用额度管理服务层。"""
from typing import List, Optional

from sqlalchemy.orm import Session

from ..models.credit_limit import CreditLimit, CreditTransaction, CreditStatus
from ..models.invoice import Invoice, InvoiceType, InvoiceStatus


class CreditLimitService:
    """客户信用额度管理业务逻辑。"""

    def __init__(self, db: Session):
        self.db = db

    # ─── 信用额度 CRUD ──────────────────────────────

    def get_credit_limit(self, customer_id: int) -> Optional[CreditLimit]:
        return (
            self.db.query(CreditLimit)
            .filter(CreditLimit.customer_id == customer_id)
            .first()
        )

    def create_credit_limit(self, data: dict) -> CreditLimit:
        """为客户设置信用额度。"""
        # 检查是否已存在
        existing = self.get_credit_limit(data["customer_id"])
        if existing:
            return self.update_credit_limit(existing.id, data)

        limit = CreditLimit(**data)
        self._recalculate_usage(limit)
        self.db.add(limit)
        self.db.commit()
        self.db.refresh(limit)
        return limit

    def update_credit_limit(self, limit_id: int, data: dict) -> Optional[CreditLimit]:
        limit = self.db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
        if not limit:
            return None
        for key, value in data.items():
            setattr(limit, key, value)
        self._recalculate_usage(limit)
        self.db.commit()
        self.db.refresh(limit)
        return limit

    def delete_credit_limit(self, limit_id: int) -> bool:
        limit = self.db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
        if not limit:
            return False
        self.db.delete(limit)
        self.db.commit()
        return True

    # ─── 额度计算与检查 ──────────────────────────────

    def _recalculate_usage(self, limit: CreditLimit) -> None:
        """重新计算客户当前已用额度。

        逻辑：未结清应收发票总额 - 已付金额 = 占用额度
        """
        usage = (
            self.db.query(Invoice)
            .filter(
                Invoice.customer_id == limit.customer_id,
                Invoice.invoice_type == InvoiceType.RECEIVABLE,
                Invoice.status.notin_([InvoiceStatus.PAID, InvoiceStatus.CANCELLED]),
            )
            .with_entities(
                (Invoice.total_amount - Invoice.paid_amount)
            )
        )
        total = sum(row[0] or 0 for row in usage.all())
        limit.current_usage = round(total, 2)
        self._update_status(limit)

    def _update_status(self, limit: CreditLimit) -> None:
        """根据使用情况更新状态。"""
        if limit.credit_limit <= 0:
            # 额度为 0 表示无信用额度，必须现结
            limit.status = CreditStatus.EXCEEDED if limit.current_usage > 0 else CreditStatus.NORMAL
            return

        usage_ratio = limit.current_usage / limit.credit_limit

        if limit.current_usage >= limit.credit_limit:
            limit.status = CreditStatus.EXCEEDED
        elif usage_ratio >= limit.warning_threshold:
            limit.status = CreditStatus.WARNING
        else:
            limit.status = CreditStatus.NORMAL

    def check_credit(self, customer_id: int, order_amount: float = 0) -> dict:
        """检查客户信用额度，判断是否允许新订单。

        Args:
            customer_id: 客户ID
            order_amount: 预估订单金额（用于预检）

        Returns:
            dict with can_place_order, status, available, etc.
        """
        limit = self.get_credit_limit(customer_id)

        if not limit:
            # 没有设置信用额度 → 允许（无限制）
            return {
                "customer_id": customer_id,
                "credit_limit": 0,
                "current_usage": 0,
                "available": 0,
                "status": "no_limit_set",
                "is_enforced": 0,
                "can_place_order": True,
                "warning_message": None,
            }

        # 刷新当前使用量
        self._recalculate_usage(limit)
        self.db.commit()

        available = limit.credit_limit - limit.current_usage
        projected_usage = limit.current_usage + order_amount
        warning_message = None

        if limit.status == CreditStatus.FROZEN:
            can_place = False
            warning_message = "客户信用额度已冻结，请联系管理员"
        elif projected_usage > limit.credit_limit and limit.is_enforced:
            can_place = False
            overage = projected_usage - limit.credit_limit
            warning_message = f"订单预估金额 {order_amount:.2f} 将超出信用额度 {overage:.2f}"
        elif projected_usage / limit.credit_limit >= limit.warning_threshold if limit.credit_limit > 0 else False:
            can_place = True
            warning_message = f"⚠️ 订单后将接近信用额度上限（使用率 {projected_usage/limit.credit_limit*100:.0f}%）"
        else:
            can_place = True

        return {
            "customer_id": customer_id,
            "credit_limit": limit.credit_limit,
            "current_usage": round(limit.current_usage, 2),
            "available": round(available, 2),
            "status": limit.status.value if isinstance(limit.status, CreditStatus) else limit.status,
            "is_enforced": limit.is_enforced,
            "can_place_order": can_place,
            "warning_message": warning_message,
        }

    # ─── 信用交易记录 ──────────────────────────────

    def record_transaction(
        self,
        customer_id: int,
        transaction_type: str,
        amount_change: float,
        reference_no: Optional[str] = None,
        description: Optional[str] = None,
        currency: str = "USD",
    ) -> CreditTransaction:
        """记录信用额度变动。"""
        limit = self.get_credit_limit(customer_id)
        if not limit:
            raise ValueError(f"No credit limit set for customer {customer_id}")

        new_balance = round(limit.current_usage + amount_change, 2)

        txn = CreditTransaction(
            customer_id=customer_id,
            transaction_type=transaction_type,
            reference_no=reference_no,
            amount_change=amount_change,
            balance_after=new_balance,
            currency=currency,
            description=description,
        )
        self.db.add(txn)

        # 更新额度使用量
        limit.current_usage = new_balance
        self._update_status(limit)

        self.db.commit()
        self.db.refresh(txn)
        return txn

    def list_transactions(
        self,
        customer_id: int,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        """查询客户信用交易记录。"""
        query = (
            self.db.query(CreditTransaction)
            .filter(CreditTransaction.customer_id == customer_id)
        )
        total = query.count()
        items = (
            query.order_by(CreditTransaction.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return {"total": total, "items": items}

    # ─── 批量刷新所有客户额度 ──────────────────────

    def refresh_all(self) -> int:
        """刷新所有客户的信用额度使用量。"""
        limits = self.db.query(CreditLimit).all()
        for limit in limits:
            self._recalculate_usage(limit)
            self.db.commit()
        return len(limits)
