"""Story 4.1：場地型別（類型正規化、HH:MM、開閉館順序）。"""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.modules.venues.schemas import VenueCreate, VenueOut, VenueUpdate, normalize_venue_type

pytestmark = pytest.mark.unit
BASE = {"name": "羽球場A", "venue_type": "羽球場", "usage_mode": "reservation", "capacity": 4,
        "open_time": "08:00", "close_time": "22:00"}


def test_類型尾端空白與全形視為同一類型():
    assert normalize_venue_type("羽球場 ") == "羽球場"
    assert normalize_venue_type("　羽球場　") == "羽球場"  # 全形空白
    assert normalize_venue_type("ＢＡＤＭＩＮＴＯＮ") == "BADMINTON"  # NFKC：全形英文轉半形
    assert VenueCreate(**{**BASE, "venue_type": " 羽球場 "}).venue_type == "羽球場"


@pytest.mark.parametrize("bad", ["8:00", "24:00", "08:60", "0800", "08:00:00", "", None, 800])
def test_時間格式只接受_HHMM(bad):
    with pytest.raises(ValidationError):
        VenueCreate(**{**BASE, "open_time": bad})


@pytest.mark.parametrize("o,c", [("22:00", "08:00"), ("08:00", "08:00")])
def test_開館須早於閉館_不跨午夜(o, c):
    with pytest.raises(ValidationError):
        VenueCreate(**{**BASE, "open_time": o, "close_time": c})


@pytest.mark.parametrize("field,val", [("usage_mode", "other"), ("capacity", 0), ("capacity", -1), ("name", "  "),
                                       ("venue_type", " "), ("status", "closed")])
def test_非法欄位值被拒(field, val):
    with pytest.raises(ValidationError):
        VenueCreate(**{**BASE, field: val})


def test_輸出為_HHMM():
    out = VenueOut(id=1, **{**BASE, "status": "open"}, created_at=datetime.now(timezone.utc))
    d = out.model_dump(mode="json")
    assert d["open_time"] == "08:00" and d["close_time"] == "22:00"


def test_更新不可空_不可null_不接受額外欄位():
    for body in ({}, {"name": None}, {"id": 5}):
        with pytest.raises(ValidationError):
            VenueUpdate(**body)
    assert VenueUpdate(capacity=3).model_fields_set == {"capacity"}
