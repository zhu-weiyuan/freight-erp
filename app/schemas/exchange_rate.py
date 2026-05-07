"""汇率管理 Schema。"""
from datetime import date, datetime
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict, Field


# ─── 币种 ──────────────────────────────────────────────

class CurrencyCreate(BaseModel):
    code: str = Field(..., max_length=10, description="ISO 4217 代码")
    name: str = Field(..., max_length=100)
    symbol: Optional[str] = Field(None, max_length=10)
    is_active: int = 1
    is_base: int = 0


class CurrencyUpdate(BaseModel):
    name: Optional[str] = None
    symbol: Optional[str] = None
    is_active: Optional[int] = None
    is_base: Optional[int] = None


class CurrencyResponse(BaseModel):
    id: int
    code: str
    name: str
    symbol: Optional[str]
    is_active: int
    is_base: int

    model_config = ConfigDict(from_attributes=True)


# ─── 汇率 ──────────────────────────────────────────────

class ExchangeRateCreate(BaseModel):
    base_currency: str = Field("USD", max_length=10)
    target_currency: str = Field(..., max_length=10)
    rate: float = Field(..., gt=0)
    rate_date: date = Field(default_factory=date.today)
    source: str = Field("manual", max_length=50)
    source_url: Optional[str] = None


class ExchangeRateUpdate(BaseModel):
    rate: Optional[float] = Field(None, gt=0)
    rate_date: Optional[date] = None
    source: Optional[str] = None
    source_url: Optional[str] = None


class ExchangeRateResponse(BaseModel):
    id: int
    base_currency: str
    target_currency: str
    rate: float
    rate_date: date
    source: str
    source_url: Optional[str]
    created_at: Optional[Union[str, datetime]]

    model_config = ConfigDict(from_attributes=True)


class ExchangeRateListResponse(BaseModel):
    total: int
    items: list[ExchangeRateResponse]


# ─── 转换工具 ──────────────────────────────────────────────

class CurrencyConvertRequest(BaseModel):
    amount: float = Field(..., gt=0)
    from_currency: str = Field(..., max_length=10)
    to_currency: str = Field(..., max_length=10)
    rate_date: Optional[date] = None  # None → 用最新


class CurrencyConvertResponse(BaseModel):
    amount: float
    from_currency: str
    to_currency: str
    rate: float
    result: float
    rate_date: date
