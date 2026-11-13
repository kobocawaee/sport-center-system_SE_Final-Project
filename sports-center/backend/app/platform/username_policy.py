"""員工帳號格式（Story 2.4）：去頭尾空白、轉小寫、1～50 碼、不可含空白。純函式，供 API、CLI create-admin 與員工登入共用。"""
import re

MAX_LENGTH = 50
RULE_MESSAGE = "員工帳號須為 1～50 碼，且不可含空白"
_WHITESPACE = re.compile(r"\s")


def normalize_username(raw: str) -> str:
    """回傳去除頭尾空白並轉小寫後的帳號（與 Email 規則一致，Admin 與 admin 視為同一帳號）；不合規拋 ValueError（訊息不含輸入值）。"""
    value = raw.strip().lower()
    if not value or len(value) > MAX_LENGTH or _WHITESPACE.search(value) or "\x00" in value:
        raise ValueError(RULE_MESSAGE)
    return value
