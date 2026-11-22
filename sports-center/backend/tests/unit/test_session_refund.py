"""課程取消報名的退款界線純函式（Story 8.5）。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.refund import session_refund

pytestmark = pytest.mark.unit
START = datetime(2026, 11, 8, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


@pytest.mark.parametrize("before,hours,expected", [
    (timedelta(hours=24), 24, 400),  # 剛好 24 小時含
    (timedelta(hours=24) - timedelta(seconds=1), 24, 0),
    (timedelta(days=3), 24, 400),
    (timedelta(minutes=1), 24, 0),
    (timedelta(hours=30), 48, 0),
    (timedelta(hours=48), 48, 400),
])
@pytest.mark.rule("R6")
def test_課程退款界線(before, hours, expected):
    assert session_refund(400, START, START - before, hours) == expected
