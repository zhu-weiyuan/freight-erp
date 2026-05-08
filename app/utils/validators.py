"""自定义校验器。"""
import re
import string


def validate_password_strength(password: str, min_length: int = 8) -> tuple[bool, str]:
    """校验密码强度。

    Returns:
        (是否通过, 失败原因)
    """
    if len(password) < min_length:
        return False, f"密码长度至少 {min_length} 个字符"
    if len(password) > 128:
        return False, "密码长度不能超过 128 个字符"

    has_upper = any(c in string.ascii_uppercase for c in password)
    has_lower = any(c in string.ascii_lowercase for c in password)
    has_digit = any(c in string.digits for c in password)
    has_special = any(c in string.punctuation for c in password)

    # 至少包含三类字符（大写/小写/数字/特殊符号）
    types_count = sum([has_upper, has_lower, has_digit, has_special])
    if types_count < 3:
        missing = []
        if not has_upper: missing.append("大写字母")
        if not has_lower: missing.append("小写字母")
        if not has_digit: missing.append("数字")
        if not has_special: missing.append("特殊符号")
        return False, f"密码至少包含以下三类字符：{'、'.join(missing)}"

    # 常见弱密码黑名单
    weak_patterns = [
        "password", "123456", "admin", "qwerty",
        "letmein", "welcome", "monkey", "dragon",
    ]
    pw_lower = password.lower()
    for pattern in weak_patterns:
        if pattern in pw_lower:
            return False, "密码包含常见弱密码模式，请更换"

    # 不能包含用户名（由调用方传入 username）
    return True, ""


def validate_password_with_username(
    password: str,
    username: str = "",
    email: str = "",
    min_length: int = 8,
) -> tuple[bool, str]:
    """校验密码强度，同时检查是否包含用户名/邮箱。

    Returns:
        (是否通过, 失败原因)
    """
    ok, msg = validate_password_strength(password, min_length)
    if not ok:
        return False, msg

    if username and len(username) >= 3 and username.lower() in password.lower():
        return False, "密码不能包含用户名"

    if email:
        local_part = email.split("@")[0].lower()
        if len(local_part) >= 3 and local_part in password.lower():
            return False, "密码不能包含邮箱前缀"

    return True, ""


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
