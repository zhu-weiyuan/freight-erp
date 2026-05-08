"""通知管理服务。"""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from ..models.notification import Notification, NotificationType


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        tenant_id: int,
        user_id: Optional[int],
        type_: str,
        title: str,
        message: str,
        ref_type: Optional[str] = None,
        ref_id: Optional[int] = None,
    ) -> Notification:
        """Create a persistent notification."""
        notif = Notification(
            tenant_id=tenant_id,
            user_id=user_id,
            type=type_,
            title=title,
            message=message,
            ref_type=ref_type,
            ref_id=ref_id,
        )
        self.db.add(notif)
        self.db.flush()
        return notif

    def list_notifications(
        self,
        tenant_id: int,
        user_id: Optional[int] = None,
        unread_only: bool = False,
        type_filter: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        """List notifications with filtering."""
        q = self.db.query(Notification).filter(
            Notification.tenant_id == tenant_id
        )

        # If user_id provided, show notifications targeted at this user OR broadcast (user_id IS NULL)
        if user_id is not None:
            q = q.filter(
                (Notification.user_id == user_id) | (Notification.user_id == None)
            )

        if unread_only:
            q = q.filter(Notification.is_read == False)

        if type_filter:
            q = q.filter(Notification.type == type_filter)

        total = q.count()
        items = (
            q.order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        unread_count = (
            self.db.query(Notification)
            .filter(
                Notification.tenant_id == tenant_id,
                Notification.is_read == False,
            )
        )
        if user_id is not None:
            unread_count = unread_count.filter(
                (Notification.user_id == user_id) | (Notification.user_id == None)
            )
        unread_count = unread_count.count()

        return {
            "total": total,
            "unread_count": unread_count,
            "items": [n.to_dict() for n in items],
        }

    def mark_read(self, tenant_id: int, notification_id: int) -> bool:
        """Mark a single notification as read."""
        notif = (
            self.db.query(Notification)
            .filter(
                Notification.id == notification_id,
                Notification.tenant_id == tenant_id,
            )
            .first()
        )
        if notif and not notif.is_read:
            notif.mark_read()
            self.db.flush()
            return True
        return False

    def mark_all_read(self, tenant_id: int, user_id: Optional[int] = None) -> int:
        """Mark all notifications as read."""
        q = self.db.query(Notification).filter(
            Notification.tenant_id == tenant_id,
            Notification.is_read == False,
        )
        if user_id is not None:
            q = q.filter(
                (Notification.user_id == user_id) | (Notification.user_id == None)
            )
        now = datetime.utcnow()
        count = 0
        for notif in q.all():
            notif.mark_read()
            count += 1
        self.db.flush()
        return count

    def mark_batch_read(self, tenant_id: int, ids: list[int]) -> int:
        """Mark specific notifications as read."""
        now = datetime.utcnow()
        count = 0
        for notif in (
            self.db.query(Notification)
            .filter(
                Notification.id.in_(ids),
                Notification.tenant_id == tenant_id,
                Notification.is_read == False,
            )
            .all()
        ):
            notif.mark_read()
            count += 1
        self.db.flush()
        return count

    def get_summary(self, tenant_id: int) -> dict:
        """Get notification counts by type for dashboard."""
        base_filter = [
            Notification.tenant_id == tenant_id,
            Notification.is_read == False,
        ]

        def count_by_type(type_: str) -> int:
            return (
                self.db.query(Notification)
                .filter(*base_filter, Notification.type == type_)
                .count()
            )

        return {
            "total_unread": (
                self.db.query(Notification).filter(*base_filter).count()
            ),
            "order_changes": count_by_type(NotificationType.ORDER.value),
            "warnings": (
                count_by_type(NotificationType.SCHEDULE_WARNING.value)
                + count_by_type(NotificationType.CUTOFF_WARNING.value)
            ),
            "overdue_invoices": count_by_type(NotificationType.OVERDUE_INVOICE.value),
            "credit_warnings": count_by_type(NotificationType.CREDIT_WARNING.value),
        }

    def cleanup_old(self, tenant_id: int, days: int = 30) -> int:
        """Delete read notifications older than N days."""
        from datetime import timedelta

        cutoff = datetime.utcnow() - timedelta(days=days)
        result = (
            self.db.query(Notification)
            .filter(
                Notification.tenant_id == tenant_id,
                Notification.is_read == True,
                Notification.created_at < cutoff,
            )
            .delete(synchronize_session="fetch")
        )
        self.db.flush()
        return result
