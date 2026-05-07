"""客户管理 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

from ..models.customer import CustomerType, FollowUpType


class ContactCreate(BaseModel):
    name: str
    title: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    wechat: Optional[str] = None
    is_primary: bool = False


class ContactResponse(BaseModel):
    id: int
    customer_id: int
    name: str
    title: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    wechat: Optional[str] = None
    is_primary: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CustomerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    customer_type: CustomerType = CustomerType.BOTH
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    tax_number: Optional[str] = None
    credit_limit: int = 0
    status: str = "active"
    notes: Optional[str] = None


class CustomerCreate(CustomerBase):
    contacts: List[ContactCreate] = []


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    customer_type: Optional[CustomerType] = None
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    tax_number: Optional[str] = None
    credit_limit: Optional[int] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class CustomerResponse(CustomerBase):
    id: int
    balance: int = 0
    created_at: datetime
    updated_at: datetime
    contacts: List[ContactResponse] = []

    model_config = ConfigDict(from_attributes=True)


class FollowUpCreate(BaseModel):
    follow_up_type: FollowUpType = FollowUpType.CALL
    content: str
    next_follow_up_date: Optional[datetime] = None


class FollowUpResponse(BaseModel):
    id: int
    customer_id: int
    follow_up_type: FollowUpType
    content: str
    next_follow_up_date: Optional[datetime] = None
    created_by: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
