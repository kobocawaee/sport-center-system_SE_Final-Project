"""Story 4.2：時段類型與計價（純函式）。"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.domain.pricing import Slot, pick_price_rule, reservation_amount, simple_amount, time_type
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit
TPE = ZoneInfo("Asia/Taipei")


@dataclass(frozen=True)
class Rule:
    venue_id: int
    time_type: str
    effective_date: date
    price: int


def dt(y, m, d, h):
    return datetime(y, m, d, h, tzinfo=TPE)


@pytest.mark.parametrize(
    "when,expected",
    [
        (dt(2026, 11, 12, 17), "weekday"),  # 週四
        (dt(2026, 11, 12, 21), "weekday"),
        (dt(2026, 11, 14, 10), "holiday"),  # 週六
        (dt(2026, 11, 15, 18), "holiday"),  # 週日
        (dt(2026, 10, 9, 10), "weekday"),  # 國定假日不特別處理
        (dt(2026, 12, 25, 10), "weekday"),
        (datetime(2026, 11, 13, 20, 0, tzinfo=timezone.utc), "holiday"),  # UTC 週五 20:00＝台北週六 04:00
        (datetime(2026, 11, 14, 10), "holiday"),  # 無時區視為台北
    ],
)
def test_時段類型(when, expected):
    assert time_type(when) == expected


def test_價格規則取使用日已生效且最晚者():
    rules = [Rule(1, "weekday", date(2026, 1, 1), 200), Rule(1, "weekday", date(2026, 11, 10), 250)]
    assert pick_price_rule(rules, 1, "weekday", date(2026, 11, 9)).price == 200
    assert pick_price_rule(rules, 1, "weekday", date(2026, 11, 10)).price == 250


def test_無對應規則丟_NO_PRICE_RULE():
    rules = [Rule(1, "weekday", date(2026, 1, 1), 200), Rule(2, "holiday", date(2026, 1, 1), 400)]
    for venue, tt, d in [
        (1, "holiday", date(2026, 11, 1)),
        (3, "weekday", date(2026, 11, 1)),
        (1, "weekday", date(2025, 12, 31)),
    ]:
        with pytest.raises(DomainError) as e:
            pick_price_rule(rules, venue, tt, d)
        assert e.value.code == "NO_PRICE_RULE"


RULES = [Rule(1, "weekday", date(2026, 1, 1), 200)]


@pytest.mark.rule("R2")
def test_兩個連續平日時段():
    slots = [Slot(1, dt(2026, 11, 12, 17)), Slot(1, dt(2026, 11, 12, 18))]
    assert reservation_amount(slots, RULES, Decimal("1.0")) == 400
    assert reservation_amount(slots, RULES, Decimal("0.5")) == 200


@pytest.mark.rule("R2")
def test_先加總再捨入一次():
    rules = [Rule(1, "weekday", date(2026, 1, 1), 101)]
    slots = [Slot(1, dt(2026, 11, 12, h)) for h in (17, 18, 19)]
    assert reservation_amount(slots, rules, Decimal("0.5")) == 152  # 303×0.5=151.5


@pytest.mark.rule("R2")
def test_half_up_不是銀行家捨入():
    rules = [Rule(1, "weekday", date(2026, 1, 1), 125)]
    assert reservation_amount([Slot(1, dt(2026, 11, 12, 17))], rules, Decimal("0.5")) == 63


def test_跨平日假日各取各的價格():
    rules = [Rule(1, "weekday", date(2026, 1, 1), 200), Rule(1, "holiday", date(2026, 1, 1), 400)]
    slots = [Slot(1, dt(2026, 11, 13, 10)), Slot(1, dt(2026, 11, 14, 10))]
    assert reservation_amount(slots, rules, Decimal("1.0")) == 600


@pytest.mark.rule("R2")
def test_simple_amount():
    assert simple_amount(300, Decimal("0.8")) == 240
    assert simple_amount(125, Decimal("0.5")) == 63


def test_空時段丟_ValueError():
    with pytest.raises(ValueError):
        reservation_amount([], RULES, Decimal("1.0"))


def test_時段無規則丟_NO_PRICE_RULE():
    with pytest.raises(DomainError) as e:
        reservation_amount([Slot(1, dt(2026, 11, 14, 10))], RULES, Decimal("1.0"))
    assert e.value.code == "NO_PRICE_RULE"


@pytest.mark.parametrize("bad", [0.5, 1, "0.5"])
def test_折扣非_Decimal_丟_TypeError(bad):
    with pytest.raises(TypeError):
        simple_amount(100, bad)
    with pytest.raises(TypeError):
        reservation_amount([Slot(1, dt(2026, 11, 12, 17))], RULES, bad)


def test_NO_PRICE_RULE_已註冊為_422():
    import app.main  # noqa: F401  確認 main.py 有匯入 booking.errors
    from app.platform.errors import _REGISTRY, ErrorSpec

    assert _REGISTRY["NO_PRICE_RULE"] == ErrorSpec(422, "此場地尚未設定價格")


# Story 10.4：R2 四種身分別計價（平日 200 元一小時）
@pytest.mark.parametrize(
    "rate,expected",
    [("1.00", 200), ("0.50", 100), ("0.50", 100), ("0.80", 160)],
    ids=["一般", "長者", "身障", "在地居民"],
)
@pytest.mark.rule("R11")
@pytest.mark.rule("R2")
def test_四種身分別折扣_場地計價(rate, expected):
    assert reservation_amount([Slot(1, dt(2026, 11, 12, 17))], RULES, Decimal(rate)) == expected
