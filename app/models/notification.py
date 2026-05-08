"""通知记录模型。"""
import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship

from ..database import Base


class NotificationType(str, enum.Enum):
    ORDER = "order"
    INVOICE = "invoice"
    SHIPMENT = "shipment"
    DOCUMENT = "document"
    SCHEDULE_WARNING = "schedule_warning"
    CUTOFF_WARNING = "cutoff_warning"
    OVERDUE_INVOICE = "overdue_invoice"
    CREDIT_WARNING = "credit_warning"
    SYSTEM = "system"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)  # Target user (None = broadcast)
    type = Column(String(32), nullable=False, index=True)
    title = Column(String(256), nullable=False)
    message = Column(Text, nullable=False)
    ref_type = Column(String(32), nullable=True)  # "order", "invoice", etc.
    ref_id = Column(Integer, nullable=True)       # Related entity ID
    is_read = Column(Boolean, default=False, index=True)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    tenant = relationship("Tenant", back_populates="notifications")

    __table_args__ = (
        Index("idx_notifications_tenant_user_created", "tenant_id", "user_id", "created_at"),
    )

    def mark_read(self):
        self.is_read = True
        self.read_at = datetime.utcnow()

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "ref_type": self.ref_type,
            "ref_id": self.ref_id,
            "is_read": self.is_read,
            "read_at": self.read_at.isoformat() if self.read_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
