"""課程場次的時間規則（Story 8.2）：純函式，無 I/O、不取時間。"""
from datetime import datetime, time

from app.platform.errors import DomainError


def within_venue_hours(start: datetime, end: datetime, open_time: time, close_time: time) -> None:
    """場次須在同一個日期內，且落在教室開閉館時間內（不要求整點，等於邊界可）。

    `start`、`end` 須為 aware 且已換算成同一時區（台北）；否則拋 `OUTSIDE_OPENING_HOURS`。
    """
    open_at = datetime.combine(start.date(), open_time, tzinfo=start.tzinfo)
    close_at = datetime.combine(start.date(), close_time, tzinfo=start.tzinfo)
    if end.date() != start.date() or start < open_at or end > close_at:
        raise DomainError(
            "OUTSIDE_OPENING_HOURS",
            {"open_time": open_time.strftime("%H:%M"), "close_time": close_time.strftime("%H:%M")},
        )
