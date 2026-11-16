"""退費試算的純函式（Story 6.2）：無 I/O、不取時間；時間與規則參數一律由呼叫端傳入。"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

_TAIPEI = ZoneInfo("Asia/Taipei")  # 刻意不 import clock：本模組不得依賴時間來源


def reservation_refund_deadline(use_date: date, days_before: int) -> datetime:
    """全額退費的截止時間（不含）：使用日往前 `days_before − 1` 天的台北 00:00。

    例：`days_before=1` → 使用日 00:00（前一天 23:59:59 仍全額）；`days_before=2` → 使用日前一天 00:00。
    """
    return datetime.combine(use_date - timedelta(days=days_before - 1), time(0), tzinfo=_TAIPEI)


def reservation_refund(amount: int, use_date: date, now: datetime, days_before: int) -> int:
    """場地預約取消的可退金額（R6）：早於 `reservation_refund_deadline` 取消全額退，否則 0。

    `days_before` 取自規則參數 `reservation_cancel_refund_days_before`（由呼叫端讀出傳入）。
    `now` 須為 aware 時間；以台北時區比較。
    """
    return amount if now.astimezone(_TAIPEI) < reservation_refund_deadline(use_date, days_before) else 0
