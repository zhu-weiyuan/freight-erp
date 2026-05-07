"""单证管理 Pydantic 模型。"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

from ..models.document import DocumentType, DocumentStatus


class DocumentBase(BaseModel):
    doc_type: DocumentType
    order_id: Optional[int] = Field(None, gt=0)
    title: Optional[str] = Field(None, max_length=200)
    reference_no: Optional[str] = Field(None, max_length=100)

    # Party info
    shipper_name: Optional[str] = Field(None, max_length=200)
    shipper_address: Optional[str] = None
    consignee_name: Optional[str] = Field(None, max_length=200)
    consignee_address: Optional[str] = None
    notify_party_name: Optional[str] = Field(None, max_length=200)
    notify_party_address: Optional[str] = None

    # Route info
    port_of_loading: Optional[str] = Field(None, max_length=100)
    port_of_discharge: Optional[str] = Field(None, max_length=100)
    place_of_delivery: Optional[str] = Field(None, max_length=100)

    # Vessel info
    vessel_name: Optional[str] = Field(None, max_length=100)
    voyage_no: Optional[str] = Field(None, max_length=50)

    # Container/Cargo summary
    container_no: Optional[str] = Field(None, max_length=100)
    seal_no: Optional[str] = Field(None, max_length=50)
    cargo_description: Optional[str] = None
    total_pieces: Optional[int] = Field(None, gt=0)
    total_weight: Optional[float] = Field(None, ge=0)
    total_volume: Optional[float] = Field(None, ge=0)

    # Dates
    issue_date: Optional[date] = None
    place_of_issue: Optional[str] = Field(None, max_length=100)

    # Customs specific
    hs_code: Optional[str] = Field(None, max_length=20)
    declared_value: Optional[float] = Field(None, ge=0)
    trade_country: Optional[str] = Field(None, max_length=100)
    customs_broker: Optional[str] = Field(None, max_length=100)

    notes: Optional[str] = None


class DocumentCreate(DocumentBase):
    pass


class DocumentUpdate(BaseModel):
    status: Optional[DocumentStatus] = None
    title: Optional[str] = Field(None, max_length=200)
    reference_no: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None
    issue_date: Optional[date] = None


class DocumentResponse(DocumentBase):
    id: int
    doc_no: str
    status: DocumentStatus
    pdf_path: Optional[str] = None
    pdf_generated_at: Optional[datetime] = None
    created_by: Optional[int] = None
    confirmed_by: Optional[int] = None
    archived_by: Optional[int] = None
    archived_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GeneratePDFRequest(BaseModel):
    """生成 PDF 请求。"""
    doc_type: DocumentType
    language: str = Field("en", pattern=r"^(en|zh)$", description="语言：en=英文, zh=中文")
    data: dict = Field(default_factory=dict, description="模板数据")


class GeneratePDFResponse(BaseModel):
    pdf_path: Optional[str] = None
    filename: str
    content_length: int
