from decimal import Decimal

import pytest
from sqlalchemy import text

from app.platform.rule_params import RuleParameterNotFound, RuleParams

pytestmark = pytest.mark.integration


def test_讀整數_且改值後即時反映(db_session):
    rules = RuleParams(db_session)
    v = rules.get("reservation_daily_cap_hours")
    assert v == 2 and isinstance(v, int)
    db_session.execute(
        text("UPDATE rule_parameter SET param_value='3' WHERE param_key='reservation_daily_cap_hours'")
    )
    assert rules.get("reservation_daily_cap_hours") == 3


def test_讀小數(db_session):
    v = RuleParams(db_session).get("punch_card_fee_rate")
    assert v == Decimal("0.10") and isinstance(v, Decimal)


def test_讀文字(db_session):
    db_session.execute(
        text(
            "INSERT INTO rule_parameter (param_key, param_value, value_type, description) "
            "VALUES ('x_text_probe', 'hello', 'text', 't')"
        )
    )
    v = RuleParams(db_session).get("x_text_probe")
    assert v == "hello" and isinstance(v, str)


def test_未知_value_type_拋錯(db_session):
    # DB CHECK 擋住未知型別，故以替身 session 模擬損壞資料
    class _Result:
        def one_or_none(self):
            return ("1", "bogus")

    class _Session:
        def execute(self, *_a, **_k):
            return _Result()

    with pytest.raises(ValueError, match="x_bogus.*bogus"):
        RuleParams(_Session()).get("x_bogus")


def test_不存在的_key(db_session):
    with pytest.raises(RuleParameterNotFound, match="no_such_key"):
        RuleParams(db_session).get("no_such_key")
