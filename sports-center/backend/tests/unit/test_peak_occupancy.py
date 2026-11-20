"""Story 9.1：尖峰在場人數的區間掃描（`reporting.service.peak_occupancy`）。"""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.modules.reporting.service import peak_occupancy

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
START, END = datetime(2026, 11, 1, tzinfo=TZ), datetime(2026, 12, 1, tzinfo=TZ)


def t(day, hour, minute=0):
    return datetime(2026, 11, day, hour, minute, tzinfo=TZ)


def iv(a, b):
    return {"entry_at": a, "exit_at": b}


def test_沒有停留區間為0():
    assert peak_occupancy([], START, END) == 0


def test_同時在場取最大值():
    assert peak_occupancy([iv(t(2, 9), t(2, 11)), iv(t(2, 10), t(2, 12)), iv(t(2, 10, 30), t(2, 10, 45))], START, END) == 3


def test_同一時刻離場與入場不算同時在場():
    assert peak_occupancy([iv(t(2, 9), t(2, 10)), iv(t(2, 10), t(2, 11))], START, END) == 1


def test_尚未離場者算到期間末_期間前入場者從期間開始算():
    assert peak_occupancy([iv(t(3, 9), None), iv(t(3, 10), t(3, 11))], START, END) == 2
    before = datetime(2026, 10, 31, 22, tzinfo=TZ)
    assert peak_occupancy([iv(before, t(1, 1)), iv(t(1, 0, 30), t(1, 2))], START, END) == 2


def test_零長度停留不計():
    assert peak_occupancy([iv(t(2, 9), t(2, 9))], START, END) == 0
