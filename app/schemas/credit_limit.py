"""信用额度 Schema。"""
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ─── 信用额度 ──────────────────────────────────────────────

class CreditLimitCreate(BaseModel):
    customer_id: int
    credit_limit: float = Field(0, ge=0)
    currency: str = "USD"
    warning_threshold: float = Field(0.8, ge=0, le=1)
    is_enforced: int = 1
    notes: Optional[str] = None


class CreditLimitUpdate(BaseModel):
    credit_limit: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None
    warning_threshold: Optional[float] = Field(None, ge=0, le=1)
    is_enforced: Optional[int] = None
    notes: Optional[str] = None


class CreditLimitResponse(BaseModel):
    id: int
    customer_id: int
    credit_limit: float
    currency: str
    current_usage: float
    status: str
    warning_threshold: float
    is_enforced: int
    available: float  # 剩余额度

    model_config = ConfigDict(from_attributes=True)


# ─── 信用交易记录 ──────────────────────────────────────────────

class CreditTransactionResponse(BaseModel):
    id: int
    customer_id: int
    transaction_type: str
    reference_no: Optional[str]
    amount_change: float
    balance_after: float
    currency: str
    description: Optional[str]
    created_at: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class CreditCheckResult(BaseModel):
    customer_id: int
    credit_limit: float
    current_usage: float
    available: float
    status: str
    is_enforced: int
    can_place_order: bool
    warning_message: Optional[str] = None
