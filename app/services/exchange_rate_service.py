"""汇率管理服务层。"""
from datetime import date, datetime
from typing import Dict, List, Optional

from datetime import date as date_type
from typing import Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..models.exchange_rate import ExchangeRate, Currency
from ..core.tenant import tenant_aware_query, inject_tenant_on_create


class ExchangeRateService:
    """汇率管理业务逻辑。"""

    def __init__(self, db: Session):
        self.db = db

    # ─── 币种 CRUD ──────────────────────────────────

    def list_currencies(self, is_active: bool = True) -> List[Currency]:
        query = tenant_aware_query(self.db, Currency)
        if is_active:
            query = query.filter(Currency.is_active == 1)
        return query.order_by(Currency.code).all()

    def get_currency(self, code: str) -> Optional[Currency]:
        return (
            tenant_aware_query(self.db, Currency)
            .filter(Currency.code == code.upper())
            .first()
        )

    def create_currency(self, data: dict) -> Currency:
        currency = Currency(**data)
        self.db.add(currency)
        self.db.commit()
        self.db.refresh(currency)
        return currency

    def update_currency(self, code: str, data: dict) -> Optional[Currency]:
        currency = self.get_currency(code)
        if not currency:
            return None
        for key, value in data.items():
            setattr(currency, key, value)
        self.db.commit()
        self.db.refresh(currency)
        return currency

    def delete_currency(self, code: str) -> bool:
        currency = self.get_currency(code)
        if not currency:
            return False
        # 基准货币不可删除
        if currency.is_base:
            raise ValueError("基准货币不可删除")
        self.db.delete(currency)
        self.db.commit()
        return True

    def init_default_currencies(self) -> None:
        """初始化默认币种（幂等操作）。"""
        defaults = [
            {"code": "USD", "name": "美元", "symbol": "$", "is_active": 1, "is_base": 1},
            {"code": "CNY", "name": "人民币", "symbol": "¥", "is_active": 1, "is_base": 0},
            {"code": "EUR", "name": "欧元", "symbol": "€", "is_active": 1, "is_base": 0},
            {"code": "GBP", "name": "英镑", "symbol": "£", "is_active": 1, "is_base": 0},
            {"code": "JPY", "name": "日元", "symbol": "¥", "is_active": 1, "is_base": 0},
            {"code": "KRW", "name": "韩元", "symbol": "₩", "is_active": 1, "is_base": 0},
            {"code": "THB", "name": "泰铢", "symbol": "฿", "is_active": 1, "is_base": 0},
            {"code": "SGD", "name": "新加坡元", "symbol": "S$", "is_active": 1, "is_base": 0},
            {"code": "HKD", "name": "港币", "symbol": "HK$", "is_active": 1, "is_base": 0},
        ]
        for d in defaults:
            if not self.get_currency(d["code"]):
                self.create_currency(d)

    # ─── 汇率 CRUD ──────────────────────────────────

    def list_rates(
        self,
        base_currency: Optional[str] = None,
        target_currency: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        query = tenant_aware_query(self.db, ExchangeRate)
        if base_currency:
            query = query.filter(ExchangeRate.base_currency == base_currency.upper())
        if target_currency:
            query = query.filter(ExchangeRate.target_currency == target_currency.upper())

        total = query.count()
        items = (
            query.order_by(desc(ExchangeRate.rate_date), desc(ExchangeRate.created_at))
            .offset(skip)
            .limit(limit)
            .all()
        )
        return {"total": total, "items": items}

    def get_latest_rate(self, base: str, target: str) -> Optional[ExchangeRate]:
        """获取某货币对的最新汇率。"""
        return (
            tenant_aware_query(self.db, ExchangeRate)
            .filter(
                ExchangeRate.base_currency == base.upper(),
                ExchangeRate.target_currency == target.upper(),
            )
            .order_by(desc(ExchangeRate.rate_date), desc(ExchangeRate.created_at))
            .first()
        )

    def get_rate_on_date(self, base: str, target: str, on_date: date_type) -> Optional[ExchangeRate]:
        """获取指定日期的汇率（精确匹配或最近的前一个日期）。"""
        # 先尝试精确匹配
        rate = (
            tenant_aware_query(self.db, ExchangeRate)
            .filter(
                ExchangeRate.base_currency == base.upper(),
                ExchangeRate.target_currency == target.upper(),
                ExchangeRate.rate_date == on_date,
            )
            .first()
        )
        if rate:
            return rate

        # 找不到精确匹配，取最近的前一个日期
        rate = (
            tenant_aware_query(self.db, ExchangeRate)
            .filter(
                ExchangeRate.base_currency == base.upper(),
                ExchangeRate.target_currency == target.upper(),
                ExchangeRate.rate_date <= on_date,
            )
            .order_by(desc(ExchangeRate.rate_date))
            .first()
        )
        return rate

    def create_rate(self, data: dict) -> ExchangeRate:
        """创建汇率记录。"""
        rate = ExchangeRate(**data)
        inject_tenant_on_create(rate)
        self.db.add(rate)
        self.db.commit()
        self.db.refresh(rate)
        return rate

    def update_rate(self, rate_id: int, data: dict) -> Optional[ExchangeRate]:
        rate = (
            tenant_aware_query(self.db, ExchangeRate)
            .filter(ExchangeRate.id == rate_id)
            .first()
        )
        if not rate:
            return None
        for key, value in data.items():
            setattr(rate, key, value)
        self.db.commit()
        self.db.refresh(rate)
        return rate

    def delete_rate(self, rate_id: int) -> bool:
        rate = (
            tenant_aware_query(self.db, ExchangeRate)
            .filter(ExchangeRate.id == rate_id)
            .first()
        )
        if not rate:
            return False
        self.db.delete(rate)
        self.db.commit()
        return True

    # ─── 货币转换 ──────────────────────────────────

    def convert(self, amount: float, from_currency: str, to_currency: str, rate_date: Optional[date] = None) -> dict:
        """货币转换。

        逻辑：
        1. 同币种 → 直接返回
        2. 有直接汇率 → 使用
        3. 通过基准货币交叉换算（A→BASE, BASE→B）
        4. 找不到汇率 → 抛出异常
        """
        from_c = from_currency.upper()
        to_c = to_currency.upper()

        if from_c == to_c:
            return {
                "amount": amount,
                "from_currency": from_c,
                "to_currency": to_c,
                "rate": 1.0,
                "result": amount,
                "rate_date": date.today().isoformat(),
            }

        # 查找直接汇率
        if rate_date:
            direct_rate = self.get_rate_on_date(from_c, to_c, rate_date)
        else:
            direct_rate = self.get_latest_rate(from_c, to_c)

        if direct_rate:
            result = round(amount * direct_rate.rate, 2)
            return {
                "amount": amount,
                "from_currency": from_c,
                "to_currency": to_c,
                "rate": direct_rate.rate,
                "result": result,
                "rate_date": direct_rate.rate_date.isoformat(),
            }

        # 交叉汇率：通过基准货币
        base_currency = self._get_base_currency()
        if base_currency:
            rate1 = self.get_latest_rate(from_c, base_currency)
            rate2 = self.get_latest_rate(base_currency, to_c)
            if rate1 and rate2:
                cross_rate = rate1.rate * rate2.rate
                result = round(amount * cross_rate, 2)
                return {
                    "amount": amount,
                    "from_currency": from_c,
                    "to_currency": to_c,
                    "rate": round(cross_rate, 6),
                    "result": result,
                    "rate_date": min(rate1.rate_date, rate2.rate_date).isoformat(),
                }

        raise ValueError(f"No exchange rate found for {from_c} → {to_c}")

    def _get_base_currency(self) -> Optional[str]:
        base = (
            tenant_aware_query(self.db, Currency)
            .filter(Currency.is_base == 1)
            .first()
        )
        return base.code if base else "USD"

    # ─── 批量转换（用于报表） ──────────────────────

    def batch_convert(
        self,
        items: List[dict],
        target_currency: str,
        rate_date: Optional[date] = None,
    ) -> List[dict]:
        """批量货币转换。items 格式：[{"amount": 100, "currency": "CNY"}, ...]"""
        results = []
        for item in items:
            try:
                converted = self.convert(
                    item["amount"],
                    item.get("currency", "USD"),
                    target_currency,
                    rate_date,
                )
                results.append(converted)
            except ValueError as e:
                results.append({
                    "amount": item["amount"],
                    "from_currency": item.get("currency", "USD"),
                    "to_currency": target_currency,
                    "rate": 0,
                    "result": 0,
                    "error": str(e),
                })
        return results
