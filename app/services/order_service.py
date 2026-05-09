"""订单业务逻辑。"""
import uuid
from datetime import datetime
from sqlalchemy.orm import Session

from typing import Optional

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

    # ─── 批量操作 ──────────────────────────────────────────────

    def batch_transition_status(
        self,
        order_ids: list[int],
        new_status: OrderStatus,
        operator_id: Optional[int] = None,
        skip_invalid: bool = False,
    ) -> dict:
        """
        批量状态流转。支持跳过无效转换或全部失败。

        Returns:
            {"total": int, "succeeded": int, "failed": int, "results": [...]} 
        """
        results = []
        succeeded = 0
        failed = 0

        # 预定义允许的状态转换（与 transition_status 一致）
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

        for order_id in order_ids:
            order = tenant_aware_query(self.db, Order).filter(Order.id == order_id).first()
            if not order:
                results.append({
                    "order_id": order_id,
                    "order_no": None,
                    "success": False,
                    "old_status": None,
                    "new_status": None,
                    "error": "订单不存在",
                })
                failed += 1
                if not skip_invalid:
                    self.db.rollback()
                    return {"total": len(order_ids), "succeeded": succeeded, "failed": failed + (len(order_ids) - len(results)), "results": results}
                continue

            allowed = allowed_transitions.get(order.status, [])
            if new_status not in allowed:
                error_msg = f"不允许从 {order.status.value} 转到 {new_status.value}"
                results.append({
                    "order_id": order_id,
                    "order_no": order.order_no,
                    "success": False,
                    "old_status": order.status.value,
                    "new_status": None,
                    "error": error_msg,
                })
                failed += 1
                if not skip_invalid:
                    self.db.rollback()
                    return {"total": len(order_ids), "succeeded": succeeded, "failed": failed + (len(order_ids) - len(results)), "results": results}
                continue

            # 执行状态转换
            old_status = order.status
            order.status = new_status
            if operator_id:
                order.operator_id = operator_id
            self.db.flush()
            self.db.refresh(order)

            # 通知（最佳努力）
            try:
                from ..core.notifications import notify_order_status_changed_sync
                notify_order_status_changed_sync(
                    order.order_no, old_status.value, new_status.value, operator_id
                )
            except Exception:
                pass

            results.append({
                "order_id": order_id,
                "order_no": order.order_no,
                "success": True,
                "old_status": old_status.value,
                "new_status": new_status.value,
                "error": None,
            })
            succeeded += 1

        self.db.commit()
        return {"total": len(order_ids), "succeeded": succeeded, "failed": failed, "results": results}

    def query_orders_for_batch(
        self,
        status: Optional[OrderStatus] = None,
        port_of_loading: Optional[str] = None,
        port_of_discharge: Optional[str] = None,
        sales_person_id: Optional[int] = None,
        operator_id: Optional[int] = None,
    ) -> dict:
        """
        批量查询：根据条件筛选订单，返回 ID 和单号列表。
        用于前端批量操作前预览匹配结果。
        """
        q = tenant_aware_query(self.db, Order)

        if status is not None:
            q = q.filter(Order.status == status)
        if port_of_loading:
            q = q.filter(Order.port_of_loading == port_of_loading)
        if port_of_discharge:
            q = q.filter(Order.port_of_discharge == port_of_discharge)
        if sales_person_id is not None:
            q = q.filter(Order.sales_person_id == sales_person_id)
        if operator_id is not None:
            q = q.filter(Order.operator_id == operator_id)

        orders = q.order_by(Order.id.asc()).all()
        return {
            "total": len(orders),
            "order_ids": [o.id for o in orders],
            "order_nos": [o.order_no for o in orders],
        }
