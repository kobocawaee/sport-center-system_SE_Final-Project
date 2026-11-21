"""Story 5.2：effective_status 的邊界（R3／R12）。"""
from datetime import date, datetime, timezone

import pytest

from app.domain.ticket_status import effective_status
from app.platform.clock import taipei_date

pytestmark = pytest.mark.unit
END = date(2026, 12, 4)


def t(status="active", remaining=3, end=END):
    return {"status": status, "remaining_uses": remaining, "end_date": end}


@pytest.mark.rule("R12")
@pytest.mark.rule("R3")
def test_到期日當天仍有效_隔天失效():
    assert effective_status(t(), date(2026, 12, 4)) == "active"
    assert effective_status(t(), date(2026, 12, 5)) == "expired"


@pytest.mark.rule("R3")
def test_剩0次且未過期為次數用完():
    assert effective_status(t(remaining=0), date(2026, 12, 3)) == "exhausted"
    assert effective_status(t(remaining=0), END) == "exhausted"


@pytest.mark.rule("R12")
def test_月票以到期日判定():
    assert effective_status(t(remaining=None), date(2026, 12, 4)) == "active"
    assert effective_status(t(remaining=None), date(2026, 12, 5)) == "expired"


@pytest.mark.parametrize("remaining", [None, 0, 3])
@pytest.mark.parametrize("today", [date(2026, 12, 1), date(2026, 12, 4), date(2027, 1, 1)])
def test_已退費一律為已退費(remaining, today):
    assert effective_status(t(status="refunded", remaining=remaining), today) == "refunded"


@pytest.mark.rule("R3")
def test_過期且剩0次為已過期():
    assert effective_status(t(remaining=0), date(2026, 12, 5)) == "expired"


def test_UTC跨日換算台北日期後到期日當天的票已過期():
    # UTC 2026-12-04 16:30 = 台北 2026-12-05 00:30；到期日 12-04 的票應為 expired
    today = taipei_date(datetime(2026, 12, 4, 16, 30, tzinfo=timezone.utc))
    assert today == date(2026, 12, 5)
    assert effective_status(t(end=date(2026, 12, 4)), today) == "expired"
    # 同一天 UTC 15:59 仍是台北 12-04，票仍有效
    before = taipei_date(datetime(2026, 12, 4, 15, 59, tzinfo=timezone.utc))
    assert effective_status(t(end=date(2026, 12, 4)), before) == "active"
