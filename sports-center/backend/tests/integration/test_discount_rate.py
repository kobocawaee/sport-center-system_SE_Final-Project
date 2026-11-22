"""Story 2.7：get_discount_rate（生效日邊界、各身分別一例、Decimal）。需要資料庫，故歸 integration。"""
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.modules.identity.public import get_discount_rate
from app.platform.uow import UnitOfWork

pytestmark = pytest.mark.integration


@pytest.fixture
def uow(db_session):
    return UnitOfWork(db_session, datetime(2026, 11, 13, 12, 0))


@pytest.mark.parametrize(
    "category,expected",
    [("general", "1.00"), ("senior", "0.50"), ("disabled", "0.50"), ("local_resident", "0.80")],
)
@pytest.mark.rule("R2")
def test_預設折扣_各身分別(uow, category, expected):
    rate = get_discount_rate(uow, category, date(2026, 11, 13))
    assert rate == Decimal(expected) and isinstance(rate, Decimal)


@pytest.mark.rule("R2")
def test_生效日邊界_前一天取舊值_當天取新值(uow, db_session):
    db_session.execute(
        text("INSERT INTO category_discount (category, rate, effective_date) VALUES ('senior', 0.60, '2026-12-01')")
    )
    assert get_discount_rate(uow, "senior", date(2026, 11, 30)) == Decimal("0.50")
    assert get_discount_rate(uow, "senior", date(2026, 12, 1)) == Decimal("0.60")
    assert get_discount_rate(uow, "senior", date(2027, 1, 1)) == Decimal("0.60")
    assert get_discount_rate(uow, "general", date(2026, 12, 1)) == Decimal("1.00")  # 其他身分別不受影響


def test_生效日之前或未知身分別拋ValueError(uow):
    with pytest.raises(ValueError):
        get_discount_rate(uow, "senior", date(1999, 12, 31))
    with pytest.raises(ValueError):
        get_discount_rate(uow, "vip", date(2026, 11, 13))


def test_同身分別同生效日不可重複(db_session):
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO category_discount (category, rate, effective_date) VALUES ('senior', 0.40, '2000-01-01')")
        )
