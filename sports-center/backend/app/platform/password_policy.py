"""密碼規則（NFR-3）：8～128 碼，且同時含英文字母與數字。純函式，供 CLI 與 Story 2.1 重用。

上限 128 碼是為了避免超長密碼拖垮 argon2 雜湊（公開註冊端點可被訪客呼叫）。
"""

MIN_LENGTH = 8
MAX_LENGTH = 128
RULE_MESSAGE = "密碼至少 8 碼，且須同時包含英文字母與數字"
TOO_LONG_MESSAGE = "密碼不可超過 128 碼"


def validate_password(plain: str) -> None:
    """不合規拋 ValueError；訊息不含輸入值（避免密碼外洩到日誌或回應）。"""
    # 先檢查長度，超長時不再掃描字元
    if len(plain) > MAX_LENGTH:
        raise ValueError(TOO_LONG_MESSAGE)
    has_letter = any(c.isascii() and c.isalpha() for c in plain)
    has_digit = any(c.isascii() and c.isdigit() for c in plain)
    if len(plain) < MIN_LENGTH or not has_letter or not has_digit:
        raise ValueError(RULE_MESSAGE)
