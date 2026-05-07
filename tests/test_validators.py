"""Validators tests — improve coverage from 64% to ≥90%."""
import pytest


@pytest.mark.parametrize("code,expected", [
    ("CNSHA", True),   # Shanghai
    ("USNYC", True),   # New York
    ("JPTKO", True),   # Tokyo
    ("cns ha", False), # lowercase + space
    ("CNSHA1", False), # 6 chars
    ("CNSH", False),   # 4 chars
    ("12345", False),  # digits only
])
def test_validate_port_code(code, expected):
    from app.utils.validators import validate_port_code
    assert validate_port_code(code) == expected


@pytest.mark.parametrize("no,expected", [
    ("MSCU1234567", True),   # Standard format
    ("ABCDEF0123456", False), # Too long
    ("MSU1234567", False),   # 3 letters (need 4)
    ("12345678901", False),  # No letters
])
def test_validate_container_no(no, expected):
    from app.utils.validators import validate_container_no
    assert validate_container_no(no) == expected


@pytest.mark.parametrize("phone,expected", [
    ("13812345678", True),   # Standard mobile
    ("15900001111", True),   # Another valid
    ("+86-138-1234-5678", True),  # International format
    ("12345678901", False),  # Starts with 12 (invalid prefix)
    ("1381234567", False),   # Too short
    ("138123456789", False), # Too long
])
def test_validate_phone(phone, expected):
    from app.utils.validators import validate_phone
    assert validate_phone(phone) == expected


@pytest.mark.parametrize("email,expected", [
    ("test@example.com", True),
    ("user.name+tag@domain.co.uk", True),
    ("a@b.c", True),
    ("invalid", False),
    ("@nodomain.com", False),
    ("noatsign", False),
])
def test_validate_email(email, expected):
    from app.utils.validators import validate_email
    assert validate_email(email) == expected


@pytest.mark.parametrize("code,expected", [
    ("123456", True),   # 6 digits (min)
    ("1234567890", True),  # 10 digits (max)
    ("12345678", True),  # 8 digits
    ("12345", False),   # 5 digits (too short)
    ("12345678901", False),  # 11 digits (too long)
    ("1234AB", False),  # Contains letters
])
def test_validate_hs_code(code, expected):
    from app.utils.validators import validate_hs_code
    assert validate_hs_code(code) == expected
