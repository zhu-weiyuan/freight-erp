"""汇率自动同步服务 — 从外部 API 获取实时汇率。

支持的数据源：
- exchangerate-api (免费 tier: 限次/月)
- 固定汇率回退（内置常见货币对）

设计原则：
- 幂等：重复调用不会产生重复记录
- 安全：网络失败不影响主流程，使用回退值
- 可配置：通过环境变量控制数据源和同步频率
"""
import os
from datetime import date, datetime
from typing import Dict, List, Optional

import httpx

from ..database import SessionLocal
from .exchange_rate_service import ExchangeRateService


# ─── 内置回退汇率（最后防线，每月更新一次） ──────────────
FALLBACK_RATES: Dict[str, float] = {
    # USD as base
    "USD_CNY": 7.24,
    "USD_EUR": 0.92,
    "USD_GBP": 0.79,
    "USD_JPY": 157.50,
    "USD_KRW": 1320.00,
    "USD_THB": 35.50,
    "USD_SGD": 1.35,
    "USD_HKD": 7.82,
    # Cross rates (non-USD base)
    "EUR_CNY": 7.87,
    "GBP_CNY": 9.17,
    "JPY_CNY": 0.046,
}


class ExchangeRateSyncError(Exception):
    """汇率同步异常。"""
    pass


class ExchangeRateSyncService:
    """汇率自动同步服务。

    Usage:
        sync = ExchangeRateSyncService(db)
        sync.sync_from_api()          # 从 API 拉取
        sync.sync_fallback()          # 使用内置回退值
        sync.get_supported_sources()  # 查看可用数据源
    """

    # 免费汇率 API 端点
    API_ENDPOINTS = {
        "exchangerate-api": "https://v6.exchangerate-api.com/v6/{key}/latest/USD",
        "frankfurter": "https://api.frankfurter.dev/latest?base=USD",
        "open-exchange-rates": "https://openexchangerates.org/api/latest.json?app_id={key}",
    }

    def __init__(self, db=None):
        self.db = db or SessionLocal()
        self.service = ExchangeRateService(self.db)
        self.api_key = os.getenv("EXCHANGE_RATE_API_KEY", "")
        self.source_name = os.getenv("EXCHANGE_RATE_SOURCE", "frankfurter")

    def get_supported_sources(self) -> List[dict]:
        """获取支持的数据源列表。"""
        return [
            {
                "id": "exchangerate-api",
                "name": "ExchangeRate-API",
                "free_tier": "1500 requests/month",
                "requires_key": True,
                "currencies": 170,
            },
            {
                "id": "frankfurter",
                "name": "Frankfurter (ECB)",
                "free_tier": "Unlimited (European Central Bank)",
                "requires_key": False,
                "currencies": 35,
            },
            {
                "id": "open-exchange-rates",
                "name": "Open Exchange Rates",
                "free_tier": "1000 requests/month",
                "requires_key": True,
                "currencies": 170,
            },
            {
                "id": "fallback",
                "name": "内置回退汇率",
                "free_tier": "N/A",
                "requires_key": False,
                "currencies": len(FALLBACK_RATES),
            },
        ]

    def sync_from_api(self, target_currencies: Optional[List[str]] = None) -> dict:
        """从外部 API 同步汇率。

        Args:
            target_currencies: 需要同步的目标货币列表，默认同步所有常用货币

        Returns:
            {"synced": int, "source": str, "date": str, "errors": [...]}
        """
        if not target_currencies:
            target_currencies = ["CNY", "EUR", "GBP", "JPY", "KRW", "THB", "SGD", "HKD"]

        errors = []
        synced = 0
        today = date.today()

        try:
            rates = self._fetch_rates(self.source_name)
        except Exception as e:
            # 尝试下一个数据源
            fallback_sources = [s for s in self.API_ENDPOINTS if s != self.source_name]
            for src in fallback_sources:
                try:
                    rates = self._fetch_rates(src)
                    self.source_name = src
                    break
                except Exception as inner_e:
                    errors.append(f"{src}: {inner_e}")
                    continue
            else:
                # 所有 API 都失败，使用回退值
                return self.sync_fallback(target_currencies)

        for target in target_currencies:
            target_upper = target.upper()
            if target_upper in rates:
                rate_value = rates[target_upper]
                existing = self.service.get_rate_on_date("USD", target_upper, today)
                if existing:
                    # 更新现有记录
                    self.service.update_rate(existing.id, {"rate": rate_value, "source": self.source_name})
                else:
                    # 创建新记录
                    self.service.create_rate({
                        "base_currency": "USD",
                        "target_currency": target_upper,
                        "rate": rate_value,
                        "rate_date": today,
                        "source": self.source_name,
                    })
                synced += 1

        return {
            "synced": synced,
            "source": self.source_name,
            "date": today.isoformat(),
            "errors": errors,
        }

    def sync_fallback(self, target_currencies: Optional[List[str]] = None) -> dict:
        """使用内置回退汇率同步。"""
        if not target_currencies:
            target_currencies = ["CNY", "EUR", "GBP", "JPY", "KRW", "THB", "SGD", "HKD"]

        synced = 0
        today = date.today()

        for target in target_currencies:
            key = f"USD_{target.upper()}"
            if key in FALLBACK_RATES:
                existing = self.service.get_rate_on_date("USD", target.upper(), today)
                if not existing:
                    self.service.create_rate({
                        "base_currency": "USD",
                        "target_currency": target.upper(),
                        "rate": FALLBACK_RATES[key],
                        "rate_date": today,
                        "source": "fallback",
                    })
                    synced += 1

        return {
            "synced": synced,
            "source": "fallback",
            "date": today.isoformat(),
            "errors": [],
        }

    def _fetch_rates(self, source: str) -> Dict[str, float]:
        """从指定数据源获取汇率。"""
        if source not in self.API_ENDPOINTS:
            raise ExchangeRateSyncError(f"Unknown source: {source}")

        endpoint = self.API_ENDPOINTS[source]

        # 替换 API key
        if "{key}" in endpoint:
            if not self.api_key:
                raise ExchangeRateSyncError(f"API key required for {source}. Set EXCHANGE_RATE_API_KEY env var.")
            endpoint = endpoint.format(key=self.api_key)
        else:
            endpoint = endpoint.format(key="")

        # 设置超时和重试
        timeout = httpx.Timeout(10.0)
        client = httpx.Client(timeout=timeout)

        try:
            response = client.get(endpoint)
            response.raise_for_status()
            data = response.json()
            return self._parse_response(data, source)
        finally:
            client.close()

    def _parse_response(self, data: dict, source: str) -> Dict[str, float]:
        """解析不同数据源的响应格式。"""
        if source == "exchangerate-api":
            return data.get("conversion_rates", {})
        elif source == "frankfurter":
            return data.get("rates", {})
        elif source == "open-exchange-rates":
            return data.get("rates", {})
        else:
            raise ExchangeRateSyncError(f"Unsupported source format: {source}")

    def get_sync_status(self) -> dict:
        """获取同步状态信息。"""
        # 检查今天的汇率是否存在
        today = date.today()
        currencies = self.service.list_currencies(is_active=True)
        currency_codes = [c.code for c in currencies if c.code != "USD"]

        missing = []
        present = []
        for code in currency_codes:
            rate = self.service.get_rate_on_date("USD", code, today)
            if rate:
                present.append({"currency": code, "rate": rate.rate, "source": rate.source})
            else:
                missing.append(code)

        return {
            "date": today.isoformat(),
            "total_currencies": len(currency_codes),
            "present": present,
            "missing": missing,
            "config": {
                "source": self.source_name,
                "has_api_key": bool(self.api_key),
            },
        }

    def close(self):
        """关闭数据库连接。"""
        if self.db:
            self.db.close()
