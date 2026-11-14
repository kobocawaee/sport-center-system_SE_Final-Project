"""Story 4.5：繳費期限純函式（R16）。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.reservation_rules import payment_deadline

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
CREATED = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)


def test_剛好24小時_期限為開始時間():
    start = CREATED + timedelta(hours=24)
    assert payment_deadline(CREATED, start) == start


def test_開始時間晚1分鐘_期限為建立後24小時():
    start = CREATED + timedelta(hours=24, minutes=1)
    assert payment_deadline(CREATED, start) == CREATED + timedelta(hours=24)


def test_開始時間早1分鐘_期限為開始時間():
    start = CREATED + timedelta(hours=23, minutes=59)
    assert payment_deadline(CREATED, start) == start


def test_期限小時數可由規則參數調整():
    assert payment_deadline(CREATED, CREATED + timedelta(days=3), 2) == CREATED + timedelta(hours=2)
