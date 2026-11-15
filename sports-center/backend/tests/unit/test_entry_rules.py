"""Story 5.5：刷卡入場的純函式（開放時間、選票順序、最近失效）。"""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.domain.entry_rules import check_opening, is_open, pick_ticket, rejection_for
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Asia/Taipei")
OPEN, CLOSE = time(8, 0), time(22, 0)


def at(h, m=0, s=0):
    return datetime(2026, 11, 5, h, m, s, tzinfo=TZ)


@pytest.mark.parametrize("now,expected", [
    (at(7, 59, 59), False), (at(8, 0), True), (at(21, 59, 59), True), (at(22, 0), False),
])
def test_開放時間邊界(now, expected):
    assert is_open(now, OPEN, CLOSE) is expected


def test_utc時間會換算為台北時間():
    assert is_open(datetime(2026, 11, 5, 2, 0, tzinfo=ZoneInfo("UTC")), OPEN, CLOSE)  # 10:00 台北


def test_狀態優先於時間且details帶開放時間():
    with pytest.raises(DomainError) as e:
        check_opening("maintenance", at(23), OPEN, CLOSE)
    assert e.value.code == "VENUE_CLOSED"
    assert e.value.details == {"reason": "maintenance", "open_time": "08:00", "close_time": "22:00"}
    with pytest.raises(DomainError) as e:
        check_opening("open", at(22), OPEN, CLOSE)
    assert e.value.details["reason"] == "outside_hours"
    check_opening("open", at(8), OPEN, CLOSE)


def t(id, kind="punch_card", end=date(2026, 12, 1), status="active", last_entry=None, created=None):
    return {"id": id, "kind": kind, "end_date": end, "effective_status": status,
            "last_entry_at": last_entry, "created_at": created or at(1)}


def test_選票順序_月票_最早到期計次卡_單次票():
    pool = [t(1, "single"), t(2, end=date(2026, 12, 10)), t(3, end=date(2026, 12, 1)), t(4, "monthly", end=date(2026, 12, 30))]
    order = []
    while pool:
        picked = pick_ticket(pool)
        order.append(picked["id"])
        pool = [x for x in pool if x["id"] != picked["id"]]
    assert order == [4, 3, 2, 1]
    assert pick_ticket([t(1, status="expired"), t(2, status="exhausted")]) is None


def test_同到期日取id小():
    assert pick_ticket([t(9), t(5)])["id"] == 5


def test_最近失效_過期晚於用完則為過期():
    exhausted = t(1, status="exhausted", last_entry=at(9))
    expired = t(2, status="expired", end=date(2026, 11, 5))  # 失效於 11-06 00:00，晚於 11-05 09:00
    assert rejection_for([exhausted, expired]).code == "TICKET_EXPIRED"


def test_最近失效_用完晚於過期則為用完():
    expired = t(1, status="expired", end=date(2026, 11, 1))
    exhausted = t(2, status="exhausted", last_entry=datetime(2026, 11, 5, 9, tzinfo=TZ))
    assert rejection_for([expired, exhausted]).code == "TICKET_EXHAUSTED"


def test_用完查無入場紀錄退回建立時間():
    assert rejection_for([t(1, status="exhausted")]).code == "TICKET_EXHAUSTED"


def test_沒有候選票為NO_VALID_TICKET():
    assert rejection_for([]).code == "NO_VALID_TICKET"
