"""Story 8.1：課程型別（名稱 trim、上限、strict 整數、PATCH 的 description 可為 null）。"""
import pytest
from pydantic import ValidationError

from app.modules.courses.schemas import CourseCreate, CourseUpdate

pytestmark = pytest.mark.unit
BASE = {"name": "瑜珈入門", "coach_id": 1, "classroom_id": 2, "seat_limit": 2, "price": 400}


def test_名稱與說明前後空白會被去掉():
    c = CourseCreate(**{**BASE, "name": "  瑜珈 ", "description": " 說明 "})
    assert c.name == "瑜珈" and c.description == "說明"


def test_空白說明視為未填():
    assert CourseCreate(**{**BASE, "description": "   "}).description is None
    u = CourseUpdate(description="  ")
    assert u.description is None and "description" in u.model_fields_set


@pytest.mark.parametrize(
    "over",
    [
        {"name": "   "}, {"name": "x" * 101}, {"seat_limit": 0}, {"seat_limit": 10000}, {"price": 0},
        {"price": 1_000_001}, {"price": "100"}, {"price": 1.5}, {"coach_id": 0}, {"classroom_id": "1"},
        {"description": "x" * 501},
    ],
)
def test_欄位違規被擋下(over):
    with pytest.raises(ValidationError):
        CourseCreate(**{**BASE, **over})


def test_驗證訊息不含輸入值():
    with pytest.raises(ValidationError) as e:
        CourseCreate(**{**BASE, "price": 987654321})
    assert "987654321" not in str(e.value.errors()[0]["msg"])


def test_更新至少一欄_description可為null其他不可():
    with pytest.raises(ValidationError):
        CourseUpdate()
    for f in ("name", "coach_id", "classroom_id", "seat_limit", "price", "status"):
        with pytest.raises(ValidationError):
            CourseUpdate(**{f: None})
    with pytest.raises(ValidationError):
        CourseUpdate(unknown=1)
    u = CourseUpdate(description=None)
    assert u.model_fields_set == {"description"} and u.description is None
