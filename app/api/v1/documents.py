"""单证管理路由。"""
import os
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.document import Document, DocumentType, DocumentStatus
from ...schemas.document import (
    DocumentCreate, DocumentUpdate, DocumentResponse,
    GeneratePDFRequest, GeneratePDFResponse,
)
from ...core.permissions import require_permission
from ...core.tenant import tenant_aware_query, inject_tenant_on_create
from ...models.user import User
from ...core.notifications import notify_document_generated
from ...utils.pdf_generator import generate_document_pdf
from ...services.document_service import DocumentService

router = APIRouter()


# --- CRUD ---

@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    skip: int = 0, limit: int = 100, doc_type: Optional[str] = None, status_filter: Optional[str] = None, db: Session = Depends(get_db),
    _user: User = Depends(require_permission("documents:read")),
):
    """列出单证。"""
    query = tenant_aware_query(db, Document)
    if doc_type:
        query = query.filter(Document.doc_type == doc_type)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    return query.offset(skip).limit(limit).all()


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(doc_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("documents:read"))):
    """获取单证详情。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    return doc


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def create_document(data: DocumentCreate, db: Session = Depends(get_db), _user=Depends(require_permission("documents:create"))):
    """创建单证。"""
    # Generate doc_no
    prefix_map = {
        DocumentType.BILL_OF_LADING: "BL",
        DocumentType.CUSTOMS_DECLARATION: "CD",
        DocumentType.COMMERCIAL_INVOICE: "CI",
        DocumentType.PACKING_LIST: "PL",
        DocumentType.CERTIFICATE_OF_ORIGIN: "CO",
        DocumentType.INSURANCE_CERTIFICATE: "IC",
        DocumentType.MATE_RECEIPT: "MR",
        DocumentType.DELIVERY_ORDER: "DO",
    }
    prefix = prefix_map.get(data.doc_type, "DOC")
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    short_uuid = uuid.uuid4().hex[:6].upper()
    doc_no = f"{prefix}-{timestamp}-{short_uuid}"

    doc = Document(doc_no=doc_no, **data.model_dump())
    inject_tenant_on_create(doc)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.put("/{doc_id}", response_model=DocumentResponse)
def update_document(doc_id: int, data: DocumentUpdate, db: Session = Depends(get_db), _user=Depends(require_permission("documents:update"))):
    """更新单证。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(doc, field, value)
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, db: Session = Depends(get_db), _user=Depends(require_permission("documents:delete"))):
    """删除单证。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    db.delete(doc)
    db.commit()


# --- PDF 生成 ---

@router.post("/generate", response_model=GeneratePDFResponse)
def generate_pdf(req: GeneratePDFRequest, _user: User = Depends(require_permission("documents:create"))):
    """生成单证 PDF。

    Args:
        doc_type: 单证类型
        language: 'en' 或 'zh'
        data: 模板数据（根据单证类型不同而不同）

    Returns:
        PDF 二进制内容（直接返回文件响应）
    """
    pdf_bytes = generate_document_pdf(req.doc_type.value, req.data, language=req.language)
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail=f"不支持的单证类型: {req.doc_type}")

    # 生成文件名
    type_names = {
        "bill_of_lading": "BillOfLading",
        "commercial_invoice": "CommercialInvoice",
        "packing_list": "PackingList",
        "customs_declaration": "CustomsDeclaration",
    }
    filename = f"{type_names.get(req.doc_type.value, 'Document')}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"

    return GeneratePDFResponse(
        filename=filename,
        content_length=len(pdf_bytes),
    )


@router.post("/generate-and-save", response_model=DocumentResponse)
async def generate_and_save(
    doc_id: int, req: GeneratePDFRequest, db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:update"))
):
    """生成 PDF 并保存到单证记录。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")

    pdf_bytes = generate_document_pdf(req.doc_type.value, req.data, language=req.language)
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail=f"不支持的单证类型: {req.doc_type}")

    # 保存 PDF 文件
    upload_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "uploads", "documents")
    os.makedirs(upload_dir, exist_ok=True)
    filename = f"{doc.doc_no}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
    pdf_path = os.path.join(upload_dir, filename)

    with open(pdf_path, "wb") as f:
        f.write(pdf_bytes)

    doc.pdf_path = pdf_path
    doc.pdf_generated_at = datetime.utcnow()
    doc.status = DocumentStatus.GENERATED
    db.commit()
    db.refresh(doc)

    # Notify about document generation
    await notify_document_generated(doc.doc_no, req.doc_type.value)
    return doc


@router.get("/download/{doc_id}")
def download_pdf(doc_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("documents:read"))):
    """下载单证 PDF。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    if not doc.pdf_path or not os.path.exists(doc.pdf_path):
        raise HTTPException(status_code=404, detail="PDF 文件未生成")

    return FileResponse(doc.pdf_path, filename=os.path.basename(doc.pdf_path), media_type="application/pdf")


# --- 状态流转 ---

@router.post("/{doc_id}/confirm", response_model=DocumentResponse)
def confirm_document(doc_id: int, db: Session = Depends(get_db), _user=Depends(require_permission("documents:update"))):
    """确认单证。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    if doc.status != DocumentStatus.GENERATED:
        raise HTTPException(status_code=400, detail=f"只有已生成的单证可以确认，当前状态: {doc.status}")
    doc.status = DocumentStatus.CONFIRMED
    db.commit()
    db.refresh(doc)
    return doc


@router.post("/{doc_id}/archive", response_model=DocumentResponse)
def archive_document(doc_id: int, db: Session = Depends(get_db), _user=Depends(require_permission("documents:update"))):
    """归档单证。"""
    doc = tenant_aware_query(db, Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="单证不存在")
    doc.status = DocumentStatus.ARCHIVED
    doc.archived_at = datetime.utcnow()
    db.commit()
    db.refresh(doc)
    return doc


# ── 单证自动生成 ──────────────────────────────────────────────

class AutoGenerateRequest(BaseModel):
    """批量生成请求。"""
    doc_types: list[str] = Field(
        description="要生成的单证类型列表，如 ['bill_of_lading', 'customs_declaration']",
        examples=[["bill_of_lading", "packing_list"]],
    )


@router.post("/auto-generate/bl", response_model=DocumentResponse)
def auto_generate_bl(
    order_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:create")),
):
    """根据订单信息自动生成提单(B/L)草稿。

    自动从订单和订单项中提取发货人、收货人、货物描述、集装箱信息等，
    生成一份可编辑的提单草稿（DRAFT 状态）。
    """
    service = DocumentService(db)
    try:
        doc = service.auto_generate_bl(order_id, created_by=_user.id)
        db.commit()
        db.refresh(doc)
        return doc
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/auto-generate/customs", response_model=DocumentResponse)
def auto_generate_customs(
    order_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:create")),
):
    """根据订单信息自动生成报关单草稿。

    自动从订单和订单项中提取经营单位、运输方式、贸易方式、商品明细等，
    生成一份可编辑的报关单草稿（DRAFT 状态）。
    """
    service = DocumentService(db)
    try:
        doc = service.auto_generate_customs(order_id, created_by=_user.id)
        db.commit()
        db.refresh(doc)
        return doc
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/auto-generate/invoice", response_model=DocumentResponse)
def auto_generate_invoice(
    order_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:create")),
):
    """根据订单信息自动生成商业发票草稿。"""
    service = DocumentService(db)
    try:
        doc = service.auto_generate_invoice(order_id, created_by=_user.id)
        db.commit()
        db.refresh(doc)
        return doc
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/auto-generate/packing-list", response_model=DocumentResponse)
def auto_generate_packing_list(
    order_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:create")),
):
    """根据订单信息自动生成装箱单草稿。"""
    service = DocumentService(db)
    try:
        doc = service.auto_generate_packing_list(order_id, created_by=_user.id)
        db.commit()
        db.refresh(doc)
        return doc
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/auto-generate/batch", response_model=list[DocumentResponse])
def auto_generate_batch(
    order_id: int,
    req: AutoGenerateRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_permission("documents:create")),
):
    """批量生成多种单证草稿。

    一次性为订单生成提单、报关单、装箱单、商业发票中的一种或多种草稿。
    """
    service = DocumentService(db)
    docs = service.batch_generate(order_id, req.doc_types, created_by=_user.id)
    db.commit()
    for doc in docs:
        db.refresh(doc)
    return docs
