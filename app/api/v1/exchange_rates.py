"""汇率管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
from ...models.exchange_rate import Currency
from ...services.exchange_rate_service import ExchangeRateService
from ...schemas.exchange_rate import (
    CurrencyCreate,
    CurrencyUpdate,
    CurrencyResponse,
    ExchangeRateCreate,
    ExchangeRateUpdate,
    ExchangeRateResponse,
    ExchangeRateListResponse,
    CurrencyConvertRequest,
    CurrencyConvertResponse,
)

router = APIRouter()


# ─── 币种管理 ──────────────────────────────────────

@router.get("/currencies", response_model=list[CurrencyResponse])
def list_currencies(
    is_active: bool = Query(True),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取币种列表。"""
    service = ExchangeRateService(db)
    return service.list_currencies(is_active=is_active)


@router.post("/currencies", response_model=CurrencyResponse, status_code=201)
def create_currency(
    data: CurrencyCreate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """新增币种。"""
    service = ExchangeRateService(db)
    return service.create_currency(data.model_dump())


@router.put("/currencies/{code}", response_model=CurrencyResponse)
def update_currency(
    code: str,
    data: CurrencyUpdate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """更新币种。"""
    service = ExchangeRateService(db)
    result = service.update_currency(code, data.model_dump(exclude_none=True))
    if not result:
        raise HTTPException(404, "Currency not found")
    return result


@router.delete("/currencies/{code}", status_code=204)
def delete_currency(
    code: str,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """删除币种（基准货币不可删除）。"""
    service = ExchangeRateService(db)
    if not service.delete_currency(code):
        raise HTTPException(404, "Currency not found")


@router.post("/currencies/init", status_code=200)
def init_currencies(
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """初始化默认币种（幂等）。"""
    service = ExchangeRateService(db)
    service.init_default_currencies()
    return {"message": "Default currencies initialized", "count": len(service.list_currencies())}


# ─── 汇率管理 ──────────────────────────────────────

@router.get("/rates", response_model=ExchangeRateListResponse)
def list_rates(
    base_currency: Optional[str] = Query(None),
    target_currency: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """查询汇率列表。"""
    service = ExchangeRateService(db)
    result = service.list_rates(base_currency, target_currency, skip, limit)
    return {"total": result["total"], "items": result["items"]}


@router.post("/rates", response_model=ExchangeRateResponse, status_code=201)
def create_rate(
    data: ExchangeRateCreate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """录入汇率。"""
    service = ExchangeRateService(db)
    return service.create_rate(data.model_dump())


@router.put("/rates/{rate_id}", response_model=ExchangeRateResponse)
def update_rate(
    rate_id: int,
    data: ExchangeRateUpdate,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """更新汇率。"""
    service = ExchangeRateService(db)
    result = service.update_rate(rate_id, data.model_dump(exclude_none=True))
    if not result:
        raise HTTPException(404, "Exchange rate not found")
    return result


@router.delete("/rates/{rate_id}", status_code=204)
def delete_rate(
    rate_id: int,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """删除汇率。"""
    service = ExchangeRateService(db)
    if not service.delete_rate(rate_id):
        raise HTTPException(404, "Exchange rate not found")


@router.get("/rates/latest/{base}-{target}", response_model=ExchangeRateResponse)
def get_latest_rate(
    base: str,
    target: str,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """获取最新汇率。"""
    service = ExchangeRateService(db)
    rate = service.get_latest_rate(base, target)
    if not rate:
        raise HTTPException(404, f"No exchange rate found for {base.upper()} → {target.upper()}")
    return rate


# ─── 货币转换 ──────────────────────────────────────

@router.post("/convert", response_model=CurrencyConvertResponse)
def convert_currency(
    data: CurrencyConvertRequest,
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """货币转换。"""
    service = ExchangeRateService(db)
    try:
        result = service.convert(data.amount, data.from_currency, data.to_currency, data.rate_date)
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
