"""订单业务逻辑。"""
import uuid
from datetime import datetime
from sqlalchemy.orm import Session

from ..models.order import Order, OrderItem, OrderStatus
from ..core.tenant import tenant_aware_query, inject_tenant_on_create


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def generate_order_no(self) -> str:
        date_str = datetime.utcnow().strftime("%Y%m%d")
        rand_str = uuid.uuid4().hex[:6].upper()
        return f"FF{date_str}{rand_str}"

    def create_order(self, data: dict, items: list[dict], sales_person_id: int) -> Order:
        order_no = self.generate_order_no()
        order_data = {k: v for k, v in data.items() if k != "items"}
        order_data["order_no"] = order_no
        order_data["sales_person_id"] = sales_person_id
        order = Order(**order_data)
        inject_tenant_on_create(order)
        self.db.add(order)
        self.db.flush()
        for item_data in items:
            item = OrderItem(order_id=order.id, **item_data)
            inject_tenant_on_create(item)
            self.db.add(item)
        self.db.commit()
        self.db.refresh(order)
        return order

    def transition_status(self, order_id: int, new_status: OrderStatus, operator_id: int | None = None) -> Order:
        """状态流转，带校验。"""
        order = tenant_aware_query(self.db, Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"订单 {order_id} 不存在")

        # Allow transitions (simplified - can be expanded)
        allowed_transitions = {
            OrderStatus.PENDING: [OrderStatus.BOOKING, OrderStatus.CANCELLED],
            OrderStatus.BOOKING: [OrderStatus.BOOKED, OrderStatus.CANCELLED],
            OrderStatus.BOOKED: [OrderStatus.PICKUP_SCHEDULED],
            OrderStatus.PICKUP_SCHEDULED: [OrderStatus.CUSTOMS_DECLARED],
            OrderStatus.CUSTOMS_DECLARED: [OrderStatus.LOADED],
            OrderStatus.LOADED: [OrderStatus.IN_TRANSIT],
            OrderStatus.IN_TRANSIT: [OrderStatus.ARRIVED],
            OrderStatus.ARRIVED: [OrderStatus.CUSTOMS_CLEARED],
            OrderStatus.CUSTOMS_CLEARED: [OrderStatus.DELIVERING],
            OrderStatus.DELIVERING: [OrderStatus.COMPLETED],
        }

        allowed = allowed_transitions.get(order.status, [])
        if new_status not in allowed:
            raise ValueError(
                f"不允许从 {order.status.value} 转到 {new_status.value}。"
                f"允许的状态: {[s.value for s in allowed]}"
            )

        old_status = order.status
        order.status = new_status
        if operator_id:
            order.operator_id = operator_id
        self.db.commit()
        self.db.refresh(order)
        # Fire notification for status change (best-effort, non-blocking)
        try:
            from ..core.notifications import notify_order_status_changed_sync
            notify_order_status_changed_sync(
                order.order_no, old_status.value, new_status.value, operator_id
            )
        except Exception:
            pass  # Notification is best-effort
        return order

    def get_orders_by_status(self, status: OrderStatus, page: int = 1, page_size: int = 50):
        q = tenant_aware_query(self.db, Order).filter(Order.status == status)
        total = q.count()
        items = q.order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return items, total
