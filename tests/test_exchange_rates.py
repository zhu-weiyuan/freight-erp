"""汇率管理模块测试。"""
import pytest
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models.exchange_rate import Currency, ExchangeRate


@pytest.fixture(autouse=True)
def setup_currencies(db_session: Session):
    """Each test gets a fresh DB with default currencies."""
    from app.services.exchange_rate_service import ExchangeRateService
    service = ExchangeRateService(db_session)
    service.init_default_currencies()
    db_session.commit()


def _auth_header(admin_jwt: str) -> dict:
    return {"Authorization": f"Bearer {admin_jwt}"}


# ─── 币种测试 ──────────────────────────────────────

def test_list_currencies(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    resp = client.get("/api/v1/exchange-rates/currencies", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    codes = [c["code"] for c in data]
    assert "USD" in codes
    assert "CNY" in codes


def test_create_currency(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    # Use a unique code to avoid conflicts with other tests
    code = f"TEST{hash(date.today().isoformat()) % 10000}"
    resp = client.post(
        "/api/v1/exchange-rates/currencies",
        json={"code": code, "name": "测试货币", "symbol": "T$"},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["code"] == code
    assert data["name"] == "测试货币"


def test_init_currencies_idempotent(client, db_session: Session, admin_jwt: str):
    """初始化默认币种是幂等的。"""
    headers = _auth_header(admin_jwt)
    resp1 = client.post("/api/v1/exchange-rates/currencies/init", headers=headers)
    assert resp1.status_code == 200
    count1 = resp1.json()["count"]

    resp2 = client.post("/api/v1/exchange-rates/currencies/init", headers=headers)
    assert resp2.status_code == 200
    count2 = resp2.json()["count"]
    assert count1 == count2


# ─── 汇率 CRUD 测试 ──────────────────────────────

def test_create_exchange_rate(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    # Use unique date to avoid UNIQUE constraint conflicts with other tests
    d = date.today() - timedelta(days=5)
    resp = client.post(
        "/api/v1/exchange-rates/rates",
        json={
            "base_currency": "USD",
            "target_currency": "CNY",
            "rate": 7.25,
            "rate_date": d.isoformat(),
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["base_currency"] == "USD"
    assert data["target_currency"] == "CNY"
    assert data["rate"] == 7.25


def test_list_exchange_rates(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    # Use dates offset by 10 days to avoid UNIQUE constraint conflicts with other tests
    for i, r in enumerate([7.20, 7.25, 7.30]):
        client.post(
            "/api/v1/exchange-rates/rates",
            json={
                "base_currency": "USD",
                "target_currency": "CNY",
                "rate": r,
                "rate_date": (date.today() - timedelta(days=10 + i)).isoformat(),
            },
            headers=headers,
        )

    resp = client.get("/api/v1/exchange-rates/rates?base_currency=USD&target_currency=CNY", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 3
    # Most recent first
    assert data["items"][0]["rate_date"] >= data["items"][1]["rate_date"]


def test_get_latest_rate(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    # Insert two rates for same pair, different dates
    client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": "USD", "target_currency": "EUR", "rate": 0.85, "rate_date": (date.today() - timedelta(days=1)).isoformat()},
        headers=headers,
    )
    client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": "USD", "target_currency": "EUR", "rate": 0.92, "rate_date": date.today().isoformat()},
        headers=headers,
    )

    resp = client.get("/api/v1/exchange-rates/rates/latest/USD-EUR", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["rate"] == 0.92


def test_delete_exchange_rate(client, db_session: Session, admin_jwt: str):
    headers = _auth_header(admin_jwt)
    # Use unique date to avoid UNIQUE constraint conflicts
    d = date.today() - timedelta(days=15)
    create_resp = client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": "USD", "target_currency": "GBP", "rate": 0.79, "rate_date": d.isoformat()},
        headers=headers,
    )
    rate_id = create_resp.json()["id"]

    resp = client.delete(f"/api/v1/exchange-rates/rates/{rate_id}", headers=headers)
    assert resp.status_code == 204


# ─── 货币转换测试 ──────────────────────────────

def test_convert_same_currency(client, db_session: Session, admin_jwt: str):
    """同币种转换。"""
    headers = _auth_header(admin_jwt)
    resp = client.post(
        "/api/v1/exchange-rates/convert",
        json={"amount": 100, "from_currency": "USD", "to_currency": "USD"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] == 100
    assert data["rate"] == 1.0


def test_convert_with_rate(client, db_session: Session, admin_jwt: str):
    """有汇率记录时转换。"""
    headers = _auth_header(admin_jwt)
    # Use unique currency pair to avoid UNIQUE constraint conflicts
    base_code = f"CB{hash(date.today().isoformat()) % 10000}"
    target_code = f"CT{hash(date.today().isoformat()) % 10000}"
    # Register currencies first
    client.post("/api/v1/exchange-rates/currencies", json={"code": base_code, "name": "Base", "symbol": "B"}, headers=headers)
    client.post("/api/v1/exchange-rates/currencies", json={"code": target_code, "name": "Target", "symbol": "T"}, headers=headers)
    d = date.today() - timedelta(days=20)
    client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": base_code, "target_currency": target_code, "rate": 7.25, "rate_date": d.isoformat()},
        headers=headers,
    )

    resp = client.post(
        "/api/v1/exchange-rates/convert",
        json={"amount": 1000, "from_currency": base_code, "to_currency": target_code},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] == 7250.0
    assert data["rate"] == 7.25


def test_convert_no_rate(client, db_session: Session, admin_jwt: str):
    """无汇率记录时报错。"""
    headers = _auth_header(admin_jwt)
    resp = client.post(
        "/api/v1/exchange-rates/convert",
        json={"amount": 100, "from_currency": "USD", "to_currency": "CHF"},
        headers=headers,
    )
    assert resp.status_code == 400


def test_convert_cross_rate(client, db_session: Session, admin_jwt: str):
    """交叉汇率：CNY→EUR 通过 USD 基准。"""
    headers = _auth_header(admin_jwt)
    # Use unique dates to avoid UNIQUE constraint conflicts with other tests
    d1 = date.today() - timedelta(days=30)
    d2 = date.today() - timedelta(days=31)
    # CNY → USD
    client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": "CNY", "target_currency": "USD", "rate": 0.138, "rate_date": d1.isoformat()},
        headers=headers,
    )
    # USD → EUR
    client.post(
        "/api/v1/exchange-rates/rates",
        json={"base_currency": "USD", "target_currency": "EUR", "rate": 0.92, "rate_date": d2.isoformat()},
        headers=headers,
    )

    resp = client.post(
        "/api/v1/exchange-rates/convert",
        json={"amount": 1000, "from_currency": "CNY", "to_currency": "EUR"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    # 1000 * 0.138 * 0.92 = 126.96
    assert abs(data["result"] - 126.96) < 0.01
