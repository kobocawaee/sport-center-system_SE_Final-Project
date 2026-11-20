"""Story 9.2：規則參數範圍與正規化（純函式）。"""
from decimal import Decimal

import pytest

from app.modules.rules.ranges import RANGES, normalize

pytestmark = pytest.mark.unit

D = Decimal


def test_比例範圍0到1含邊界():
    k = "punch_card_fee_rate"
    assert normalize(k, D("0")) == "0" and normalize(k, D("1")) == "1"
    assert normalize(k, D("-0.1")) is None and normalize(k, D("1.5")) is None and normalize(k, D("1.0001")) is None


def test_比例正規化去尾端0():
    assert normalize("punch_card_fee_rate", D("0.150")) == "0.15"
    assert normalize("punch_card_fee_rate", D("0.10")) == "0.1"
    assert normalize("punch_card_fee_rate", D("0.5E-1")) == "0.05"  # 不得出現科學記號


@pytest.mark.parametrize("key", [k for k, r in RANGES.items() if r.integer])
def test_整數參數下限1上限依表(key):
    r = RANGES[key]
    assert normalize(key, D(0)) is None and normalize(key, D(-3)) is None
    assert normalize(key, D(1)) == "1" and normalize(key, r.max) == str(int(r.max))
    assert normalize(key, r.max + 1) is None
    assert normalize(key, D("7.5")) is None
    assert normalize(key, D("1.0")) == "1"  # 1.0 與 1 等值


def test_九個整數參數加一個比例共十個():
    assert len(RANGES) == 10 and sum(1 for r in RANGES.values() if not r.integer) == 1


def test_上限採人工決定A():
    expected = {
        "reservation_window_days": 365, "reservation_cancel_refund_days_before": 365, "suspension_days": 3650,
        "payment_deadline_hours": 720, "session_cancel_refund_hours_before": 720, "waitlist_cutoff_hours": 720,
        "checkin_window_minutes": 1440, "reservation_daily_cap_hours": 24, "suspension_threshold": 1000,
    }
    assert {k: int(RANGES[k].max) for k in expected} == expected


def test_NaN與無限大被拒():
    assert normalize("suspension_days", D("NaN")) is None and normalize("suspension_days", D("Infinity")) is None


def test_負零存成0():
    assert normalize("punch_card_fee_rate", D("-0.0")) == "0" and normalize("punch_card_fee_rate", D("-0")) == "0"


# 生效方式（Story 9.2 審查決定 D1）：依各消費端實際讀取時機逐一核對
EFFECT_EXPECTED = {
    "reservation_window_days": "new_only",  # booking/service.py：建立預約時檢查
    "reservation_daily_cap_hours": "new_only",  # 建立預約時檢查
    "payment_deadline_hours": "new_only",  # 建立／遞補當下算好存在資料列
    "checkin_window_minutes": "immediate",  # 點交與未到場判定當下才讀
    "punch_card_fee_rate": "immediate",  # 退費當下讀（access/payable.py）
    "suspension_threshold": "immediate",  # 記點當下讀（compliance/service.py）
    "suspension_days": "immediate",
    "reservation_cancel_refund_days_before": "immediate",  # 取消當下讀（booking/payable.py）
    "session_cancel_refund_hours_before": "immediate",  # 取消當下讀（courses/service.py）
    "waitlist_cutoff_hours": "immediate",  # 遞補與 job 當下讀
}


@pytest.mark.parametrize("key,effect", sorted(EFFECT_EXPECTED.items()))
def test_每個參數的生效方式標註(key, effect):
    assert RANGES[key].effect == effect


def test_生效方式表涵蓋所有參數():
    assert set(EFFECT_EXPECTED) == set(RANGES)
