"""汇率工具。"""
from datetime import date
from typing import Optional

# Simplified exchange rates (in production, use API like exchangerate-api)
_BASE_RATES: dict[str, float] = {
    "USD": 1.0,
    "CNY": 7.24,
    "EUR": 0.92,
    "JPY": 156.5,
    "GBP": 0.79,
    "HKD": 7.82,
    "SGD": 1.35,
}


def get_rate(from_currency: str, to_currency: str) -> float:
    """Get exchange rate from one currency to another."""
    from_rate = _BASE_RATES.get(from_currency.upper(), None)
    to_rate = _BASE_RATES.get(to_currency.upper(), None)
    if from_rate is None or to_rate is None:
        raise ValueError(f"Unsupported currency: {from_currency} -> {to_currency}")
    return to_rate / from_rate


def convert(amount: float, from_currency: str, to_currency: str) -> float:
    """Convert amount between currencies."""
    if from_currency.upper() == to_currency.upper():
        return amount
    rate = get_rate(from_currency, to_currency)
    return round(amount * rate, 2)


def supported_currencies() -> list[str]:
    return list(_BASE_RATES.keys())
