"""密碼規則（NFR-3）：至少 8 碼，且同時含英文字母與數字。純函式，供 CLI 與 Story 2.1 重用。"""

MIN_LENGTH = 8
RULE_MESSAGE = "密碼至少 8 碼，且須同時包含英文字母與數字"


def validate_password(plain: str) -> None:
    """不合規拋 ValueError；訊息不含輸入值（避免密碼外洩到日誌或回應）。"""
    has_letter = any(c.isascii() and c.isalpha() for c in plain)
    has_digit = any(c.isascii() and c.isdigit() for c in plain)
    if len(plain) < MIN_LENGTH or not has_letter or not has_digit:
        raise ValueError(RULE_MESSAGE)
