"""Exchange rate service tests — improve coverage from 66% to ≥85%.

Each test uses a unique currency pair (via counter-based codes) to avoid UNIQUE constraint conflicts.
"""
from datetime import date, timedelta

import pytest

_test_counter = 0


def _pair():
    """Return a unique base+target currency pair that won't conflict with real currencies."""
    global _test_counter
    _test_counter += 1
    return f"TB{_test_counter}", f"TT{_test_counter}"


# ─── Currency CRUD (safe, shared) ──────────────────────────────

def test_list_currencies(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    assert len(service.list_currencies(is_active=True)) >= 8


def test_list_currencies_inactive(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    service.update_currency("HKD", {"is_active": 0})
    assert len(service.list_currencies(is_active=True)) < len(service.list_currencies(is_active=False))


def test_get_currency(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    c = service.get_currency("usd")
    assert c is not None and c.code == "USD"


def test_get_currency_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).get_currency("XYZ") is None


def test_create_currency(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    c = service.create_currency({"code": "AUD", "name": "澳元", "symbol": "A$", "is_active": 1, "is_base": 0})
    assert c.code == "AUD"


def test_update_currency(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    assert service.update_currency("CNY", {"name": "人民币-CNY"}).name == "人民币-CNY"


def test_update_currency_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).update_currency("XYZ", {"name": "test"}) is None


def test_delete_currency(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    assert service.delete_currency("HKD") is True


def test_delete_base_currency_raises(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    with pytest.raises(ValueError, match="基准货币不可删除"):
        service.delete_currency("USD")


def test_delete_currency_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).delete_currency("XYZ") is False


def test_init_default_currencies_idempotent(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    c1 = len(service.list_currencies())
    service.init_default_currencies()
    assert len(service.list_currencies()) == c1


# ─── Rate CRUD (isolated via unique pairs) ─────────────────────

def test_list_rates(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    bd = date(2030, 1, 1)
    for i in range(5):
        service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.2 + i * 0.01, "rate_date": bd + timedelta(days=i), "created_by": admin_user.id})
    result = service.list_rates(base_currency=base, target_currency=target)
    assert result["total"] == 5
    assert len(service.list_rates(base_currency=base, target_currency=target, skip=2, limit=2)["items"]) == 2


def test_get_latest_rate(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    bd = date(2030, 1, 1)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.10, "rate_date": bd, "created_by": admin_user.id})
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.25, "rate_date": bd + timedelta(days=4), "created_by": admin_user.id})
    assert service.get_latest_rate(base, target).rate == 7.25


def test_get_latest_rate_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).get_latest_rate("XXX", "YYY") is None


def test_get_rate_on_date_exact(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    td = date(2030, 1, 1)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.20, "rate_date": td, "created_by": admin_user.id})
    assert service.get_rate_on_date(base, target, td).rate == 7.20


def test_get_rate_on_date_fallback(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    bd = date(2030, 1, 1)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.15, "rate_date": bd, "created_by": admin_user.id})
    r = service.get_rate_on_date(base, target, bd + timedelta(days=2))
    assert r is not None and r.rate == 7.15


def test_get_rate_on_date_future_only(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    fd = date(2030, 6, 1)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.30, "rate_date": fd, "created_by": admin_user.id})
    assert service.get_rate_on_date(base, target, fd - timedelta(days=7)) is None


def test_create_and_update_rate(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    r = service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.20, "rate_date": date(2030, 1, 1), "created_by": admin_user.id})
    assert service.update_rate(r.id, {"rate": 7.25}).rate == 7.25


def test_update_rate_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).update_rate(99999, {"rate": 1.0}) is None


def test_delete_rate(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    r = service.create_rate({"base_currency": base, "target_currency": target, "rate": 7.20, "rate_date": date(2030, 1, 1), "created_by": admin_user.id})
    assert service.delete_rate(r.id) is True


def test_delete_rate_not_found(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    assert ExchangeRateService(db_session).delete_rate(99999) is False


# ─── Currency conversion (isolated via unique pairs) ────────────

def test_convert_same_currency(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    r = ExchangeRateService(db_session).convert(100, "USD", "USD")
    assert r["result"] == 100 and r["rate"] == 1.0


def test_convert_direct_rate(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 0.85, "rate_date": date(2030, 1, 1), "created_by": admin_user.id})
    r = service.convert(100, base, target)
    assert r["result"] == 85.0 and r["rate"] == 0.85


def test_convert_cross_rate(db_session, admin_user):
    """Cross-rate: A→BASE + BASE→B when no direct A→B exists."""
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()  # Creates USD as base
    bd = date(2030, 1, 1)
    # Create EUR→USD and USD→CNY, but NOT EUR→CNY directly
    service.create_rate({"base_currency": "EUR", "target_currency": "USD", "rate": 1.08, "rate_date": bd, "created_by": admin_user.id})
    service.create_rate({"base_currency": "USD", "target_currency": "CNY", "rate": 7.20, "rate_date": bd, "created_by": admin_user.id})
    r = service.convert(100, "EUR", "CNY")
    expected = round(1.08 * 7.20, 6)
    assert abs(r["rate"] - expected) < 0.001


def test_convert_no_rate_raises(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    with pytest.raises(ValueError, match="No exchange rate found"):
        service.convert(100, "XXX", "YYY")


def test_convert_with_date(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    bd = date(2030, 1, 1)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 0.85, "rate_date": bd, "created_by": admin_user.id})
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 0.90, "rate_date": bd + timedelta(days=4), "created_by": admin_user.id})
    r = service.convert(100, base, target, rate_date=bd)
    assert r["result"] == 85.0


def test_batch_convert(db_session, admin_user):
    from app.services.exchange_rate_service import ExchangeRateService
    base, target = _pair()
    service = ExchangeRateService(db_session)
    service.create_rate({"base_currency": base, "target_currency": target, "rate": 0.85, "rate_date": date(2030, 1, 1), "created_by": admin_user.id})
    results = service.batch_convert([{"amount": 100, "currency": base}, {"amount": 200, "currency": base}], target)
    assert len(results) == 2 and results[0]["result"] == 85.0 and results[1]["result"] == 170.0


def test_batch_convert_with_errors(db_session):
    from app.services.exchange_rate_service import ExchangeRateService
    results = ExchangeRateService(db_session).batch_convert([{"amount": 100, "currency": "XXX"}], "YYY")
    assert len(results) == 1 and results[0]["result"] == 0 and "error" in results[0]
