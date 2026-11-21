"""Story 4.5：繳費期限純函式（R16）。"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.domain.reservation_rules import check_daily_cap, check_slot_rules, payment_deadline, to_taipei
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
CREATED = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)


@pytest.mark.rule("R16")
def test_剛好24小時_期限為開始時間():
    start = CREATED + timedelta(hours=24)
    assert payment_deadline(CREATED, start) == start


@pytest.mark.rule("R16")
def test_開始時間晚1分鐘_期限為建立後24小時():
    start = CREATED + timedelta(hours=24, minutes=1)
    assert payment_deadline(CREATED, start) == CREATED + timedelta(hours=24)


@pytest.mark.rule("R16")
def test_開始時間早1分鐘_期限為開始時間():
    start = CREATED + timedelta(hours=23, minutes=59)
    assert payment_deadline(CREATED, start) == start


@pytest.mark.rule("R16")
def test_期限小時數可由規則參數調整():
    assert payment_deadline(CREATED, CREATED + timedelta(days=3), 2) == CREATED + timedelta(hours=2)


OPEN, CLOSE = time(8), time(22)
TODAY = CREATED.date()


def _check(start, hours=1, window=14, now=CREATED):
    return check_slot_rules(start, hours, OPEN, CLOSE, TODAY, window, now)


def _code(start, **kw):
    with pytest.raises(DomainError) as e:
        _check(start, **kw)
    return e.value.code


def test_to_taipei_無時區視為台北_UTC會換算():
    assert to_taipei(datetime(2026, 11, 6, 10, 0)) == datetime(2026, 11, 6, 10, 0, tzinfo=TZ)
    assert to_taipei(datetime(2026, 11, 6, 2, 0, tzinfo=ZoneInfo("UTC"))) == datetime(2026, 11, 6, 10, 0, tzinfo=TZ)
    assert to_taipei(datetime(2026, 11, 6, 16, 0, tzinfo=ZoneInfo("UTC"))).date().isoformat() == "2026-11-07"


@pytest.mark.rule("R9")
def test_時段檢查通過_回傳結束時間與使用日():
    end, use_date = _check(datetime(2026, 11, 6, 10, tzinfo=TZ), hours=2)
    assert end == datetime(2026, 11, 6, 12, tzinfo=TZ) and use_date.isoformat() == "2026-11-06"


@pytest.mark.parametrize("start,hours,expected", [
    (datetime(2026, 11, 6, 10, 30, tzinfo=TZ), 1, "INVALID_SLOT"),
    (datetime(2026, 11, 6, 7, tzinfo=TZ), 1, "OUTSIDE_OPENING_HOURS"),
    (datetime(2026, 11, 6, 21, tzinfo=TZ), 2, "OUTSIDE_OPENING_HOURS"),  # 跨出閉館
    (datetime(2026, 11, 6, 20, tzinfo=TZ), 6, "OUTSIDE_OPENING_HOURS"),  # 跨日一律歸營業時間
    (datetime(2026, 11, 25, 10, tzinfo=TZ), 1, "OUT_OF_WINDOW"),
    (datetime(2026, 11, 5, 10, tzinfo=TZ), 1, "SLOT_IN_PAST"),  # 開始時間 ＝ 現在
])
@pytest.mark.rule("R9")
def test_時段檢查_各錯誤碼(start, hours, expected):
    assert _code(start, hours=hours) == expected


def test_時段檢查順序_多項違規時先檢查者決定錯誤():
    # 同時「非整點」＋「營業時間外」＋「過去」→ INVALID_SLOT；營業時間外＋窗口外 → OUTSIDE_OPENING_HOURS；窗口外＋過去不可能同時
    assert _code(datetime(2026, 11, 5, 6, 30, tzinfo=TZ)) == "INVALID_SLOT"
    assert _code(datetime(2026, 12, 25, 7, tzinfo=TZ)) == "OUTSIDE_OPENING_HOURS"
    assert _code(datetime(2026, 11, 5, 7, tzinfo=TZ)) == "OUTSIDE_OPENING_HOURS"  # 過去且營業時間外 → 營業時間先


@pytest.mark.parametrize("booked,requested,cap,ok", [
    (0, 1, 2, True), (0, 2, 2, True), (0, 3, 2, False),
    (1, 1, 2, True), (1, 2, 2, False), (2, 1, 2, False),
    (2, 1, 3, True),  # 規則參數改為 3
])
@pytest.mark.rule("R10")
def test_R10每日上限_合計不得超過上限(booked, requested, cap, ok):
    from datetime import date
    if ok:
        check_daily_cap(date(2026, 11, 6), "羽球場", booked, requested, cap)
        return
    with pytest.raises(DomainError) as e:
        check_daily_cap(date(2026, 11, 6), "羽球場", booked, requested, cap)
    assert e.value.code == "DAILY_CAP_EXCEEDED"
    assert e.value.details == {"use_date": "2026-11-06", "venue_type": "羽球場", "booked_hours": booked,
                               "requested_hours": requested, "cap_hours": cap}


def test_兩段檢查_format先於timing_且與組合函式一致():
    """Story 7.2 把 ②④⑤ 拆成兩段（中間插入 ③ 停權檢查）；組合函式行為不變。"""
    from app.domain.reservation_rules import check_slot_format, check_slot_timing

    ok = to_taipei(datetime(2026, 11, 10, 14, 0))
    end, use_date = check_slot_format(ok, 1, OPEN, CLOSE)
    assert (end, use_date) == _check(ok)
    # 窗口外且不整點：第一段先失敗（② 在 ④ 前）
    with pytest.raises(DomainError) as e:
        _check(to_taipei(datetime(2026, 11, 30, 14, 30)))
    assert e.value.code == "INVALID_SLOT"
    with pytest.raises(DomainError) as e:
        check_slot_timing(to_taipei(datetime(2026, 11, 30, 14, 0)), datetime(2026, 11, 30).date(), TODAY, 14, CREATED)
    assert e.value.code == "OUT_OF_WINDOW"
    with pytest.raises(DomainError) as e:
        check_slot_timing(CREATED, TODAY, TODAY, 14, CREATED)  # 開始時間 ≤ 現在
    assert e.value.code == "SLOT_IN_PAST"


# Story 10.4：R9 預約窗口第 0、14、15 天（CREATED 為 2026-11-05 10:00，視窗 14 天）
@pytest.mark.parametrize("day,ok", [(5, True), (19, True), (20, False)], ids=["第0天", "第14天", "第15天"])
@pytest.mark.rule("R9")
def test_預約窗口_第0_14_15天(day, ok):
    start = datetime(2026, 11, day, 14, tzinfo=TZ)
    if ok:
        _check(start)
        return
    assert _code(start) == "OUT_OF_WINDOW"
