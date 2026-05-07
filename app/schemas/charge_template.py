"""费用模板 Pydantic 模型。"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


# --- 请求 ---

class ChargeTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="模板名称")
    description: Optional[str] = Field(None, description="描述")
    category: str = Field(..., description="费用分类")
    unit: str = Field("flat", description="计费单位: flat/per_container/per_ton/per_cbm/per_pkg")
    unit_price: float = Field(..., ge=0, description="单价")
    currency: str = Field("USD", description="币种")
    transport_mode: Optional[str] = Field(None, description="运输方式")
    origin_port: Optional[str] = Field(None, description="起运港")
    destination_port: Optional[str] = Field(None, description="目的港")
    invoice_type: str = Field(..., pattern=r"^(receivable|payable)$", description="应收/应付")


class ChargeTemplateUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    unit_price: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = None
    transport_mode: Optional[str] = None
    origin_port: Optional[str] = None
    destination_port: Optional[str] = None
    invoice_type: Optional[str] = None
    is_active: Optional[bool] = None


# --- 响应 ---

class ChargeTemplateResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    category: str
    unit: str
    unit_price: float
    currency: str
    transport_mode: Optional[str]
    origin_port: Optional[str]
    destination_port: Optional[str]
    invoice_type: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChargeTemplateListResponse(BaseModel):
    total: int
    items: List[ChargeTemplateResponse] = []


# --- 快捷创建发票行 ---

class TemplateApplyRequest(BaseModel):
    """根据模板批量生成发票行项目。"""
    template_ids: List[int] = Field(..., description="要应用的模板ID列表")
    quantity: float = Field(1, gt=0, description="数量（用于 per_container 等计费）")


class TemplateApplyResponse(BaseModel):
    lines: List[dict] = []  # 生成的发票行项目列表
