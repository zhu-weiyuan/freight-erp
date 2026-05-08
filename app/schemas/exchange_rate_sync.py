"""汇率同步相关 Pydantic schema。"""
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class SyncResult(BaseModel):
    """同步结果。"""
    synced: int = Field(0, description="成功同步的货币对数量")
    source: str = Field(..., description="数据来源")
    date: str = Field(..., description="汇率日期 (ISO format)")
    errors: List[str] = Field(default_factory=list, description="错误信息列表")


class SyncStatus(BaseModel):
    """同步状态。"""
    date: str = Field(..., description="查询日期")
    total_currencies: int = Field(0, description="总货币数")
    present: List[Dict] = Field(default_factory=list, description="已有汇率")
    missing: List[str] = Field(default_factory=list, description="缺失的货币")
    config: Dict = Field(default_factory=dict, description="当前配置")


class SourceInfo(BaseModel):
    """数据源信息。"""
    id: str = Field(..., description="数据源 ID")
    name: str = Field(..., description="数据源名称")
    free_tier: str = Field(..., description="免费额度说明")
    requires_key: bool = Field(False, description="是否需要 API Key")
    currencies: int = Field(0, description="支持的货币数量")


class SyncConfig(BaseModel):
    """同步配置。"""
    source: str = Field("frankfurter", description="数据源 ID")
    api_key: Optional[str] = Field(None, description="API Key（如需）")
    target_currencies: List[str] = Field(
        default_factory=lambda: ["CNY", "EUR", "GBP", "JPY", "KRW", "THB", "SGD", "HKD"],
        description="目标货币列表",
    )
