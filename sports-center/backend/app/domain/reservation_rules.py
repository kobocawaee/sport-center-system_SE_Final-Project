"""場地預約的純函式規則（Story 4.5）：無 I/O、不取時間，時間一律由呼叫端傳入。"""
from datetime import datetime, timedelta


def payment_deadline(created_at: datetime, start_at: datetime, deadline_hours: int = 24) -> datetime:
    """繳費期限（R16）：建立後 `deadline_hours` 小時，但不晚於使用開始時間。"""
    return min(created_at + timedelta(hours=deadline_hours), start_at)
