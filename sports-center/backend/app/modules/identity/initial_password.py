"""系統產生的初始密碼（代註冊、重設會員密碼）。純函式，符合 NFR-3（`validate_password`）。"""
import secrets

from app.platform.password_policy import validate_password

# 去掉易混淆字元（0/O、1/l/I）；仍同時含英文字母與數字
_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz"
_DIGITS = "23456789"
LENGTH = 10


def generate_initial_password() -> str:
    """10 碼隨機密碼，至少各一個英文字母與數字；以 `secrets` 產生，並以 `validate_password` 自檢。"""
    chars = [secrets.choice(_LETTERS), secrets.choice(_DIGITS)]
    chars += [secrets.choice(_LETTERS + _DIGITS) for _ in range(LENGTH - 2)]
    secrets.SystemRandom().shuffle(chars)
    password = "".join(chars)
    validate_password(password)
    return password
