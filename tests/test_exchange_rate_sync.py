"""汇率自动同步服务测试。"""
import pytest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

from app.services.exchange_rate_sync import (
    ExchangeRateSyncService,
    FALLBACK_RATES,
    ExchangeRateSyncError,
)


# ─── 服务层测试 ──────────────────────────────────────

class TestExchangeRateSyncService:
    """测试 ExchangeRateSyncService 核心逻辑。"""

    def test_get_supported_sources(self, db_session):
        sync = ExchangeRateSyncService(db_session)
        sources = sync.get_supported_sources()
        assert len(sources) >= 4
        source_ids = [s["id"] for s in sources]
        assert "frankfurter" in source_ids
        assert "fallback" in source_ids

    def test_sync_fallback_creates_rates(self, db_session):
        """测试回退汇率同步。使用 KRW/THB 避免与其他测试的 UNIQUE 约束冲突。"""
        from app.services.exchange_rate_service import ExchangeRateService
        ExchangeRateService(db_session).init_default_currencies()

        sync = ExchangeRateSyncService(db_session)
        result = sync.sync_fallback(["KRW", "THB"])
        assert result["source"] == "fallback"
        assert result["synced"] >= 2
        assert len(result["errors"]) == 0

    def test_sync_fallback_idempotent(self, db_session):
        """测试回退同步的幂等性：同一天重复调用不产生重复记录。"""
        from app.services.exchange_rate_service import ExchangeRateService
        from app.models.exchange_rate import ExchangeRate
        
        ExchangeRateService(db_session).init_default_currencies()
        # 清除今天的汇率记录，确保干净的测试环境
        today = date.today()
        db_session.query(ExchangeRate).filter(
            ExchangeRate.rate_date == today,
            ExchangeRate.target_currency == "KRW",
        ).delete()
        db_session.commit()

        sync = ExchangeRateSyncService(db_session)
        result1 = sync.sync_fallback(["KRW"])
        assert result1["synced"] == 1

        # 第二次调用应该不创建新记录
        result2 = sync.sync_fallback(["KRW"])
        assert result2["synced"] == 0

    def test_sync_status(self, db_session):
        """测试同步状态查询。使用 KRW/THB 避免 UNIQUE 约束冲突。"""
        from app.services.exchange_rate_service import ExchangeRateService
        ExchangeRateService(db_session).init_default_currencies()

        sync = ExchangeRateSyncService(db_session)
        sync.sync_fallback(["KRW", "THB"])

        status = sync.get_sync_status()
        assert status["date"] == date.today().isoformat()
        assert status["total_currencies"] >= 2
        present_codes = [p["currency"] for p in status["present"]]
        assert "KRW" in present_codes
        assert "THB" in present_codes

    def test_sync_status_config(self, db_session):
        """测试同步状态中的配置信息。"""
        sync = ExchangeRateSyncService(db_session)
        status = sync.get_sync_status()
        config = status["config"]
        assert "source" in config
        assert "has_api_key" in config

    def test_fallback_rates_integrity(self):
        """测试内置回退汇率数据完整性。"""
        assert "USD_CNY" in FALLBACK_RATES
        assert "USD_EUR" in FALLBACK_RATES
        assert all(isinstance(v, (int, float)) for v in FALLBACK_RATES.values())
        assert all(v > 0 for v in FALLBACK_RATES.values())

    def test_unknown_source_raises_error(self, db_session):
        """测试未知数据源抛出异常。"""
        sync = ExchangeRateSyncService(db_session)
        with pytest.raises(ExchangeRateSyncError):
            sync._fetch_rates("nonexistent_source")

    def test_api_key_required(self, db_session):
        """测试需要 API Key 的数据源在没有 key 时抛出异常。"""
        sync = ExchangeRateSyncService(db_session)
        sync.api_key = ""
        with pytest.raises(ExchangeRateSyncError):
            sync._fetch_rates("exchangerate-api")

    def test_sync_fallback_no_duplicates(self, db_session):
        """测试回退同步不会产生重复的货币对记录。使用 KRW/THB/SGD 避免 UNIQUE 约束冲突。"""
        from app.services.exchange_rate_service import ExchangeRateService
        from app.models.exchange_rate import ExchangeRate

        ExchangeRateService(db_session).init_default_currencies()

        sync = ExchangeRateSyncService(db_session)
        # 同步三次
        for _ in range(3):
            sync.sync_fallback(["KRW", "THB", "SGD"])

        # 检查今天的记录数（每种货币对只有一条）
        today = date.today()
        krw_count = db_session.query(ExchangeRate).filter(
            ExchangeRate.base_currency == "USD",
            ExchangeRate.target_currency == "KRW",
            ExchangeRate.rate_date == today,
        ).count()
        assert krw_count == 1

    def test_sync_fallback_preserves_source(self, db_session):
        """测试回退同步正确记录数据来源。使用 SGD 避免 UNIQUE 约束冲突。"""
        from app.services.exchange_rate_service import ExchangeRateService
        from app.models.exchange_rate import ExchangeRate

        ExchangeRateService(db_session).init_default_currencies()

        sync = ExchangeRateSyncService(db_session)
        sync.sync_fallback(["SGD"])

        rate = db_session.query(ExchangeRate).filter(
            ExchangeRate.base_currency == "USD",
            ExchangeRate.target_currency == "SGD",
            ExchangeRate.rate_date == date.today(),
        ).first()
        assert rate is not None
        assert rate.source == "fallback"


# ─── API 端点测试 ──────────────────────────────────────

class TestExchangeRateSyncAPI:
    """测试汇率同步 API 端点。"""

    def test_sync_fallback_endpoint(self, client, admin_jwt):
        """测试回退同步 API 端点。使用 KRW/THB 避免 UNIQUE 约束冲突。"""
        response = client.post(
            "/api/v1/exchange-rates/sync/fallback",
            params={"target_currencies": ["KRW", "THB"]},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "synced" in data
        assert data["source"] == "fallback"

    def test_sync_status_endpoint(self, client, admin_jwt):
        """测试同步状态 API 端点。"""
        response = client.get(
            "/api/v1/exchange-rates/sync/status",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "date" in data
        assert "present" in data
        assert "missing" in data
        assert "config" in data

    def test_sync_sources_endpoint(self, client, admin_jwt):
        """测试数据源列表 API 端点。"""
        response = client.get(
            "/api/v1/exchange-rates/sync/sources",
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 4

    def test_sync_endpoint_requires_auth(self, client):
        """测试同步端点需要认证。"""
        response = client.post("/api/v1/exchange-rates/sync/fallback")
        assert response.status_code in (401, 403)

    def test_sync_api_endpoint_fallback(self, client, admin_jwt):
        """测试 API 同步端点（fallback 模式，无需网络）。
        
        使用 KRW/THB 避免与 test_exchange_rates.py 的 UNIQUE 约束冲突。
        """
        response = client.post(
            "/api/v1/exchange-rates/sync",
            params={"target_currencies": ["KRW", "THB"]},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert response.status_code == 200
        data = response.json()
        # Should fall back to built-in rates since no API key configured
        assert "synced" in data
        assert "source" in data
        assert "date" in data
