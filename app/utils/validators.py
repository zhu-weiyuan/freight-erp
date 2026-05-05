"""自定义校验器。"""
import re


def validate_port_code(code: str) -> bool:
    """Validate UN/LOCODE port code (e.g., CNSHA, USNYC)."""
    return bool(re.match(r"^[A-Z]{2}[A-Z]{3}$", code.upper()))


def validate_container_no(no: str) -> bool:
    """Validate container number format (4 letters + 7 digits)."""
    return bool(re.match(r"^[A-Z]{4}\d{7}$", no.upper()))


def validate_phone(phone: str) -> bool:
    """Validate Chinese phone number."""
    return bool(re.match(r"^1[3-9]\d{9}$", phone)) or bool(re.match(r"^\+?86-\d{3}-\d{4}-\d{4}$", phone))


def validate_email(email: str) -> bool:
    """Basic email validation."""
    return bool(re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", email))


def validate_hs_code(code: str) -> bool:
    """Validate HS code (6-10 digits)."""
    return bool(re.match(r"^\d{6,10}$", code))
