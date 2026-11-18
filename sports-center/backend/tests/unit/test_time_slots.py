"""Story 8.2：課程場次營業時間規則（純函式）。"""
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.domain.time_slots import within_venue_hours
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
OPEN, CLOSE = time(8, 0), time(22, 0)


def at(day: int, h: int, m: int = 0) -> datetime:
    return datetime(2026, 11, day, h, m, tzinfo=TZ)


@pytest.mark.parametrize(
    "start,end",
    [(at(8, 10), at(8, 11)), (at(8, 8), at(8, 9)), (at(8, 21), at(8, 22)), (at(8, 9, 17), at(8, 10, 43)), (at(8, 8), at(8, 22))],
)
def test_落在營業時間內_含邊界與非整點(start, end):
    within_venue_hours(start, end, OPEN, CLOSE)


@pytest.mark.parametrize(
    "start,end",
    [(at(8, 7), at(8, 8)), (at(8, 21, 30), at(8, 22, 30)), (at(8, 23), at(9, 1)), (at(8, 20), at(9, 9)), (at(8, 7, 59), at(8, 9))],
)
def test_超出營業時間或跨日_拋OUTSIDE_OPENING_HOURS(start, end):
    with pytest.raises(DomainError) as exc:
        within_venue_hours(start, end, OPEN, CLOSE)
    assert exc.value.code == "OUTSIDE_OPENING_HOURS"
    assert exc.value.details == {"open_time": "08:00", "close_time": "22:00"}
