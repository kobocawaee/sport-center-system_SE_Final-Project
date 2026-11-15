"""Story 5.1：票種型別（名稱 trim、上限、strict 整數、PATCH 的 uses 可為 null）。"""
import pytest
from pydantic import ValidationError

from app.modules.access.schemas import TicketTypeCreate, TicketTypeUpdate, merged_problems

pytestmark = pytest.mark.unit
BASE = {"name": "健身房10次卡", "venue_id": 1, "kind": "punch_card", "uses": 10, "valid_days": 90, "price": 1000}


def test_名稱前後空白會被去掉():
    assert TicketTypeCreate(**{**BASE, "name": "  單次票 "}).name == "單次票"


@pytest.mark.parametrize(
    "over",
    [
        {"name": "   "}, {"name": "x" * 101}, {"uses": 0}, {"uses": 1000}, {"valid_days": 0}, {"valid_days": 3651},
        {"price": 0}, {"price": 1_000_001}, {"price": "100"}, {"price": 1.5}, {"venue_id": 0}, {"kind": "yearly"},
    ],
)
def test_欄位違規被擋下(over):
    with pytest.raises(ValidationError):
        TicketTypeCreate(**{**BASE, **over})


def test_驗證訊息不含輸入值():
    with pytest.raises(ValidationError) as e:
        TicketTypeCreate(**{**BASE, "price": 987654321})
    assert "987654321" not in str(e.value.errors()[0]["msg"])


def test_跨欄位規則():
    assert merged_problems("punch_card", 10) == []
    assert merged_problems("single", None) == [] and merged_problems("monthly", None) == []
    assert merged_problems("punch_card", None)[0]["field"] == "uses"
    assert merged_problems("single", 1)[0]["field"] == "uses"
    assert merged_problems("monthly", 5)[0]["field"] == "uses"


def test_更新至少一欄_uses可為null其他不可():
    with pytest.raises(ValidationError):
        TicketTypeUpdate()
    with pytest.raises(ValidationError):
        TicketTypeUpdate(price=None)
    with pytest.raises(ValidationError):
        TicketTypeUpdate(unknown=1)
    u = TicketTypeUpdate(kind="monthly", uses=None)
    assert u.model_fields_set == {"kind", "uses"} and u.uses is None
