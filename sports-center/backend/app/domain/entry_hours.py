"""離場計費時數的純函式（Story 5.7）：無 I/O、不取時間，時間由呼叫端傳入。"""
from datetime import datetime
from math import ceil


def billable_hours(entry_at: datetime, exit_at: datetime) -> int:
    """計費時數：不滿 1 小時以 1 小時計，最少 1 小時；整點算整數（60 分＝1、61 分＝2）。
    離場早於入場（開發時鐘倒退）或剛好相同時一律計 1 小時。"""
    seconds = (exit_at - entry_at).total_seconds()
    return max(1, ceil(seconds / 3600))


def stay_minutes(entry_at: datetime, exit_at: datetime) -> int:
    """停留分鐘數（無條件捨去，最少 0），僅供畫面顯示。"""
    return max(0, int((exit_at - entry_at).total_seconds() // 60))
