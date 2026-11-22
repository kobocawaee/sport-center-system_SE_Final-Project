"""Story 6.2 AC11：`reservation_refund` 純函式邊界（台北時區、退費期限天數由參數傳入）。"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.domain.refund import reservation_refund, reservation_refund_deadline

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
USE = date(2026, 11, 7)


def at(day: int, h: int, m: int = 0, s: int = 0) -> datetime:
    return datetime(2026, 11, day, h, m, s, tzinfo=TZ)


@pytest.mark.rule("R6")
def test_前一天235959全額():
    assert reservation_refund(200, USE, at(6, 23, 59, 59), 1) == 200


@pytest.mark.rule("R6")
def test_使用日當天000000不退():
    assert reservation_refund(200, USE, at(7, 0, 0, 0), 1) == 0


@pytest.mark.rule("R6")
def test_當天開始前不退_很早前全額():
    assert reservation_refund(200, USE, at(7, 5), 1) == 0
    assert reservation_refund(200, USE, at(1, 9), 1) == 200


@pytest.mark.rule("R6")
def test_兩天前期限_前兩天以前全額_前一天起不退():
    assert reservation_refund(200, USE, at(5, 23, 59, 59), 2) == 200
    assert reservation_refund(200, USE, at(6, 0, 0, 0), 2) == 0
    assert reservation_refund(200, USE, at(6, 23, 59, 59), 2) == 0


@pytest.mark.rule("R6")
def test_時區換算_UTC時間仍以台北日界線判定():
    utc = ZoneInfo("UTC")
    # 台北 11/06 23:59:59 ＝ UTC 11/06 15:59:59；台北 11/07 00:00:00 ＝ UTC 11/06 16:00:00
    assert reservation_refund(200, USE, datetime(2026, 11, 6, 15, 59, 59, tzinfo=utc), 1) == 200
    assert reservation_refund(200, USE, datetime(2026, 11, 6, 16, 0, 0, tzinfo=utc), 1) == 0


@pytest.mark.rule("R6")
def test_期限時間點():
    assert reservation_refund_deadline(USE, 1) == at(7, 0)
    assert reservation_refund_deadline(USE, 2) == at(6, 0)
