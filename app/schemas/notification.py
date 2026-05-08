"""通知 Schema。"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class NotificationCreate(BaseModel):
    """Internal: create a notification."""
    user_id: Optional[int] = None
    type: str
    title: str
    message: str
    ref_type: Optional[str] = None
    ref_id: Optional[int] = None


class NotificationResponse(BaseModel):
    id: int
    type: str
    title: str
    message: str
    ref_type: Optional[str] = None
    ref_id: Optional[int] = None
    is_read: bool
    read_at: Optional[str] = None
    created_at: str

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    total: int
    unread_count: int
    items: list[NotificationResponse]


class NotificationBatchRead(BaseModel):
    """Mark specific notifications as read."""
    ids: list[int]


class NotificationSummary(BaseModel):
    """Dashboard summary of notification counts."""
    total_unread: int
    order_changes: int
    warnings: int
    overdue_invoices: int
    credit_warnings: int
