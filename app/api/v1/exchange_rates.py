"""汇率管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException

from ...database import get_db
from ...core.security import get_current_user
from ...models.user import User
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
from ...schemas.exchange_rate_sync import (
    SyncResult,
    SyncStatus,
    SourceInfo,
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


# ─── 汇率同步 ──────────────────────────────────────

@router.post("/sync", response_model=SyncResult)
def sync_exchange_rates(
    target_currencies: Optional[list[str]] = Query(None, description="目标货币列表，默认全部常用货币"),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """从外部 API 同步最新汇率。

    - 优先使用配置的数据源（环境变量 EXCHANGE_RATE_SOURCE）
    - 失败时自动尝试其他数据源
    - 所有 API 失败时使用内置回退值
    - 幂等操作：同一天不会产生重复记录
    """
    from ...services.exchange_rate_sync import ExchangeRateSyncService
    sync = ExchangeRateSyncService(db)
    try:
        return sync.sync_from_api(target_currencies)
    finally:
        sync.close()


@router.post("/sync/fallback", response_model=SyncResult)
def sync_fallback_rates(
    target_currencies: Optional[list[str]] = Query(None, description="目标货币列表，默认全部常用货币"),
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """使用内置回退汇率同步（当外部 API 不可用时）。"""
    from ...services.exchange_rate_sync import ExchangeRateSyncService
    sync = ExchangeRateSyncService(db)
    try:
        return sync.sync_fallback(target_currencies)
    finally:
        sync.close()


@router.get("/sync/status", response_model=SyncStatus)
def get_sync_status(
    db=Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """查看汇率同步状态（今天哪些货币已有汇率，哪些缺失）。"""
    from ...services.exchange_rate_sync import ExchangeRateSyncService
    sync = ExchangeRateSyncService(db)
    try:
        return sync.get_sync_status()
    finally:
        sync.close()


@router.get("/sync/sources", response_model=list[SourceInfo])
def list_sync_sources(
    _user: User = Depends(get_current_user),
):
    """获取可用的汇率数据源列表。"""
    from ...services.exchange_rate_sync import ExchangeRateSyncService
    sync = ExchangeRateSyncService()
    try:
        return sync.get_supported_sources()
    finally:
        sync.close()
