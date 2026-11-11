from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.platform.clock import FixedClock, OffsetClock, SystemClock, build_clock, taipei_date
from app.platform.settings import Settings

pytestmark = pytest.mark.unit
TAIPEI = ZoneInfo("Asia/Taipei")
T = datetime(2026, 11, 5, 10, 0, tzinfo=TAIPEI)


def test_fixed_clock_returns_aware_taipei():
    now = FixedClock(T).now()
    assert now.tzinfo is not None and now.utcoffset() == timedelta(hours=8)
    assert str(now.tzinfo) == "Asia/Taipei"


def test_fixed_clock_converts_utc_input_to_taipei():
    now = FixedClock(datetime(2026, 11, 5, 2, 0, tzinfo=timezone.utc)).now()
    assert now == T and str(now.tzinfo) == "Asia/Taipei"


def test_taipei_date_crosses_midnight():
    utc = datetime(2026, 11, 4, 16, 30, tzinfo=timezone.utc)
    assert taipei_date(utc).isoformat() == "2026-11-05"


def test_offset_set_then_advance_is_exact():
    clock = OffsetClock(FixedClock(datetime(2026, 1, 1, 0, 0, tzinfo=TAIPEI)))
    clock.set(T)
    clock.advance(timedelta(minutes=90))
    assert clock.now() == datetime(2026, 11, 5, 11, 30, tzinfo=TAIPEI)


def test_offset_follows_base_clock():
    base = FixedClock(datetime(2026, 1, 1, 0, 0, tzinfo=TAIPEI))
    clock = OffsetClock(base)
    clock.set(T)
    base.advance(timedelta(minutes=5))
    assert clock.now() == T + timedelta(minutes=5)


def test_offset_reset_returns_to_base():
    base = FixedClock(T)
    clock = OffsetClock(base)
    clock.advance(timedelta(days=3))
    clock.reset()
    assert clock.now() == base.now()


def test_build_clock_production_is_readonly_system_clock():
    clock = build_clock(Settings(app_env="production"))
    assert type(clock) is SystemClock
    assert not hasattr(clock, "set") and not hasattr(clock, "advance")


@pytest.mark.parametrize("env", ["dev", "test", "demo"])
def test_build_clock_non_production_is_offset(env):
    assert isinstance(build_clock(Settings(app_env=env)), OffsetClock)
