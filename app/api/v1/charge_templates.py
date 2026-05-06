"""费用模板路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException, status

from ...database import get_db
from ...core.security import get_current_user
from ...core.tenant import tenant_aware_query, inject_tenant_on_create
from ...models.user import User
from ...models.charge_template import ChargeTemplate
from ...schemas.charge_template import (
    ChargeTemplateCreate,
    ChargeTemplateUpdate,
    ChargeTemplateResponse,
    ChargeTemplateListResponse,
    TemplateApplyRequest,
    TemplateApplyResponse,
)
from ...services.charge_template_service import ChargeTemplateService

router = APIRouter()


@router.get("/", response_model=ChargeTemplateListResponse)
def list_templates(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    category: Optional[str] = Query(None),
    invoice_type: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """查询费用模板列表。"""
    service = ChargeTemplateService(db)
    result = service.list_templates(skip, limit, category, invoice_type, keyword=keyword)
    return {"total": result["total"], "items": result["items"]}


@router.get("/categories")
def get_categories(
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取费用分类选项。"""
    service = ChargeTemplateService(db)
    return service.get_category_options()


@router.post("/", response_model=ChargeTemplateResponse, status_code=status.HTTP_201_CREATED)
def create_template(
    data: ChargeTemplateCreate,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建费用模板。"""
    service = ChargeTemplateService(db)
    template_data = data.model_dump()
    template_data["created_by"] = current_user.id
    template = service.create_template(template_data)
    return template


@router.get("/{template_id}", response_model=ChargeTemplateResponse)
def get_template(
    template_id: int,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取单个费用模板。"""
    service = ChargeTemplateService(db)
    template = service.get_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    return template


@router.put("/{template_id}", response_model=ChargeTemplateResponse)
def update_template(
    template_id: int,
    data: ChargeTemplateUpdate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """更新费用模板。"""
    service = ChargeTemplateService(db)
    template = service.update_template(template_id, data.model_dump(exclude_unset=True))
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    return template


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: int,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """删除费用模板（软删除）。"""
    service = ChargeTemplateService(db)
    if not service.delete_template(template_id):
        raise HTTPException(status_code=404, detail="模板不存在")


@router.post("/apply", response_model=TemplateApplyResponse)
def apply_templates(
    req: TemplateApplyRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """根据模板批量生成发票行项目。

    用于创建发票时快速填充费用明细。
    """
    service = ChargeTemplateService(db)
    lines = service.apply_templates(req.template_ids, req.quantity)
    return {"lines": lines}
