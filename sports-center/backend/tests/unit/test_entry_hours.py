"""Story 5.7：離場計費時數的純函式。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.entry_hours import billable_hours, stay_minutes

pytestmark = pytest.mark.unit
T0 = datetime(2026, 11, 5, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


@pytest.mark.parametrize(
    "minutes, hours",
    [(0, 1), (1, 1), (40, 1), (59, 1), (60, 1), (61, 2), (120, 2), (121, 3), (150, 3)],
)
@pytest.mark.rule("R3")
def test_不滿一小時以一小時計(minutes, hours):
    assert billable_hours(T0, T0 + timedelta(minutes=minutes)) == hours


@pytest.mark.rule("R3")
def test_秒數也進位():
    assert billable_hours(T0, T0 + timedelta(hours=1, seconds=1)) == 2


@pytest.mark.rule("R3")
def test_時鐘倒退計一小時_停留為0():
    early = T0 - timedelta(hours=3)
    assert billable_hours(T0, early) == 1
    assert stay_minutes(T0, early) == 0


@pytest.mark.rule("R3")
def test_停留分鐘數捨去():
    assert stay_minutes(T0, T0 + timedelta(minutes=59, seconds=59)) == 59
    assert stay_minutes(T0, T0 + timedelta(minutes=90)) == 90
