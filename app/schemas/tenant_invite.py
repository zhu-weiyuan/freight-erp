"""租户邀请 Schema。"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class InviteCreate(BaseModel):
    """创建邀请请求。"""
    email: EmailStr
    role: str = "viewer"  # UserRole value
    expires_days: int = Field(7, ge=1, le=30)


class InviteAccept(BaseModel):
    """接受邀请请求。"""
    token: str
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=6)
    full_name: Optional[str] = None


class InviteResponse(BaseModel):
    id: int
    tenant_id: int
    token: str
    email: Optional[str]
    role: str
    status: str
    expires_at: datetime
    created_by: int
    accepted_by: Optional[int]
    accepted_at: Optional[datetime]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InviteListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[InviteResponse]


class InviteDetailResponse(InviteResponse):
    """包含租户名称的邀请详情。"""
    tenant_name: str = ""
