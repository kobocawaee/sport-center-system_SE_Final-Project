"""會員票券有效狀態的純函式（Story 5.2）：無 I/O、不取時間，`today` 由呼叫端傳入（台北日期）。

規則與資料庫函式 `member_ticket_effective(on_date)` 相同，兩者以測試逐列比對（AD-8），不得各自改條件。
"""
from datetime import date
from typing import Mapping

ACTIVE = "active"
EXPIRED = "expired"
EXHAUSTED = "exhausted"
REFUNDED = "refunded"


def effective_status(ticket: Mapping, today: date) -> str:
    """回傳 `active|expired|exhausted|refunded`。

    優先序：已退費 → 已過期（今天晚於到期日；到期日當天仍有效）→ 次數用完（剩 0 次）→ 有效。
    月票的 `remaining_uses` 為 None，不會是 `exhausted`。
    """
    if ticket["status"] == "refunded":
        return REFUNDED
    if today > ticket["end_date"]:
        return EXPIRED
    if ticket["remaining_uses"] == 0:
        return EXHAUSTED
    return ACTIVE
