"""租户管理 Schema。"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TenantCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=50)
    plan: str = "free"  # TenantPlan value
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None


class TenantUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    status: Optional[str] = None  # TenantStatus value
    plan: Optional[str] = None
    max_users: Optional[int] = None
    max_orders_per_month: Optional[int] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None


class TenantResponse(BaseModel):
    id: int
    name: str
    slug: str
    status: str
    plan: str
    max_users: Optional[int]
    max_orders_per_month: Optional[int]
    contact_name: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TenantListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[TenantResponse]


class TenantStats(BaseModel):
    tenant_id: int
    user_count: int
    order_count: int
    invoice_count: int
