"""Story 6.3：會員票券退費的純函式（金額與「能不能退」的唯一判斷）。"""
from decimal import Decimal

import pytest

from app.domain.refund import check_refundable, is_refundable, punch_card_refund, single_or_monthly_refund
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit
FEE = Decimal("0.10")


@pytest.mark.rule("R3")
def test_AC1_計次卡付款1000_總10_剩5_手續費10百分比_退450():
    assert punch_card_refund(1000, 5, 10, FEE) == 450


@pytest.mark.rule("R3")
def test_AC2_付款999_總7_剩3_四捨五入到整數且不超過付款():
    # 999 × 3 ÷ 7 × 0.9 = 385.33…
    assert punch_card_refund(999, 3, 7, FEE) == 385
    assert punch_card_refund(999, 3, 7, FEE) <= 999


@pytest.mark.rule("R3")
def test_剛好_點五_是四捨五入而不是銀行家捨入():
    # 50 × 1 ÷ 10 × 0.9 = 4.5 → 5（銀行家捨入會得 4）
    assert punch_card_refund(50, 1, 10, FEE) == 5
    # 25 × 1 ÷ 10 × 1 = 2.5 → 3（內建 round(2.5) 會得 2）
    assert punch_card_refund(25, 1, 10, Decimal("0")) == 3
    assert round(2.5) == 2  # 對照：內建 round 是銀行家捨入，本函式不可用它


@pytest.mark.rule("R3")
def test_費率為0與1_以及剩餘為總數與零():
    assert punch_card_refund(1000, 10, 10, Decimal("0")) == 1000
    assert punch_card_refund(1000, 5, 10, Decimal("1")) == 0
    assert punch_card_refund(1000, 0, 10, FEE) == 0


@pytest.mark.rule("R3")
def test_結果不超過付款金額():
    assert punch_card_refund(1, 1, 1, Decimal("0")) == 1


@pytest.mark.parametrize("args", [(100, 1, 0, FEE), (100, 11, 10, FEE), (100, -1, 10, FEE), (100, 1, 10, Decimal("1.1")), (100, 1, 10, Decimal("-0.1"))])
def test_不合理參數拋ValueError(args):
    with pytest.raises(ValueError):
        punch_card_refund(*args)


@pytest.mark.rule("R13")
def test_AC3_單次票與月票未入場_全額退():
    assert single_or_monthly_refund(300, False) == 300


@pytest.mark.rule("R13")
def test_曾入場_拋TICKET_USED_NOT_REFUNDABLE():
    with pytest.raises(DomainError) as e:
        single_or_monthly_refund(300, True)
    assert e.value.code == "TICKET_USED_NOT_REFUNDABLE"


def code_of(*args):
    with pytest.raises(DomainError) as e:
        check_refundable(*args)
    return e.value.code


@pytest.mark.rule("R13")
def test_有效且未入場_可退():
    for kind in ("single", "punch_card", "monthly"):
        check_refundable("active", kind, False, False)
        assert is_refundable("active", kind, False, False)


@pytest.mark.parametrize("status", ["expired", "exhausted", "refunded"])
@pytest.mark.rule("R13")
def test_AC5_不是有效_TICKET_NOT_REFUNDABLE(status):
    assert code_of(status, "punch_card", False, False) == "TICKET_NOT_REFUNDABLE"
    assert not is_refundable(status, "punch_card", False, False)


@pytest.mark.rule("R13")
def test_不是有效的月票優先於曾入場_回TICKET_NOT_REFUNDABLE():
    assert code_of("expired", "monthly", False, True) == "TICKET_NOT_REFUNDABLE"
    assert code_of("refunded", "monthly", False, True) == "TICKET_NOT_REFUNDABLE"


@pytest.mark.rule("R13")
def test_AC4_月票曾入場_TICKET_USED_NOT_REFUNDABLE():
    assert code_of("active", "monthly", False, True) == "TICKET_USED_NOT_REFUNDABLE"


@pytest.mark.rule("R13")
def test_AC11_月票在場中_回TICKET_USED_NOT_REFUNDABLE_先於在場中判斷():
    assert code_of("active", "monthly", True, True) == "TICKET_USED_NOT_REFUNDABLE"


@pytest.mark.rule("R13")
def test_AC11_計次卡在場中_TICKET_NOT_REFUNDABLE():
    assert code_of("active", "punch_card", True, True) == "TICKET_NOT_REFUNDABLE"
    assert not is_refundable("active", "punch_card", True, True)


@pytest.mark.rule("R3")
def test_計次卡曾入場已離場_仍可退():
    check_refundable("active", "punch_card", False, True)
