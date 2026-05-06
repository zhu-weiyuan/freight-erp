"""信用额度管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
from ...services.credit_limit_service import CreditLimitService
from ...schemas.credit_limit import (
    CreditLimitCreate,
    CreditLimitUpdate,
    CreditLimitResponse,
    CreditTransactionResponse,
    CreditCheckResult,
)

router = APIRouter()


# ─── 信用额度 CRUD ──────────────────────────────────────

@router.post("/", response_model=CreditLimitResponse, status_code=201)
def create_credit_limit(
    data: CreditLimitCreate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """为客户设置信用额度。"""
    service = CreditLimitService(db)
    result = service.create_credit_limit(data.model_dump())
    return {**result.__dict__, "available": result.credit_limit - result.current_usage}


@router.put("/{limit_id}", response_model=CreditLimitResponse)
def update_credit_limit(
    limit_id: int,
    data: CreditLimitUpdate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """更新信用额度。"""
    service = CreditLimitService(db)
    result = service.update_credit_limit(limit_id, data.model_dump(exclude_none=True))
    if not result:
        raise HTTPException(404, "Credit limit not found")
    return {**result.__dict__, "available": result.credit_limit - result.current_usage}


@router.delete("/{limit_id}", status_code=204)
def delete_credit_limit(
    limit_id: int,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """删除信用额度设置。"""
    service = CreditLimitService(db)
    if not service.delete_credit_limit(limit_id):
        raise HTTPException(404, "Credit limit not found")


@router.get("/{limit_id}", response_model=CreditLimitResponse)
def get_credit_limit(
    limit_id: int,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取信用额度详情。"""
    from ...models.credit_limit import CreditLimit
    service = CreditLimitService(db)
    result = service.db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if not result:
        raise HTTPException(404, "Credit limit not found")
    return {**result.__dict__, "available": result.credit_limit - result.current_usage}


@router.post("/check", response_model=CreditCheckResult)
def check_credit(
    customer_id: int = Query(...),
    order_amount: float = Query(0, ge=0),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """检查客户信用额度，判断是否允许新订单。"""
    service = CreditLimitService(db)
    return service.check_credit(customer_id, order_amount)


@router.post("/refresh-all", status_code=200)
def refresh_all(
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """刷新所有客户信用额度。"""
    service = CreditLimitService(db)
    count = service.refresh_all()
    return {"message": f"Refreshed {count} customer credit limits"}


# ─── 信用交易记录 ──────────────────────────────────────

@router.get("/transactions/{customer_id}")
def list_transactions(
    customer_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """查询客户信用交易记录。"""
    service = CreditLimitService(db)
    return service.list_transactions(customer_id, skip, limit)
