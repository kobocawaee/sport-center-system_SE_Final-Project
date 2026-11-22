"""Story 5.7：刷卡離場（POST /venues/{id}/exit-scan）。"""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.integration.test_entry_scan import NOW, base, give, jump, remaining, rows, scan
from tests.integration.test_ticket_types import PW, env  # noqa: F401  (env 為 fixture)
from tests.integration.test_venue_capacity import new_member, set_capacity

pytestmark = pytest.mark.integration


def xscan(c, venue_id, member_no):
    return c.post(f"/api/v1/venues/{venue_id}/exit-scan", json={"member_no": member_no})


def enter_then_exit_at(env, minutes, *, kind="punch_card", remaining_uses=6):
    """10:00 入場後，在 10:00 + minutes 離場；回傳 (回應, engine)。"""
    app, engine, ids, no, fd = base(env)
    give(engine, ids, kind=kind, remaining=remaining_uses)
    assert scan(fd, ids["健身房"], no).status_code == 201
    fd = jump(app, NOW + timedelta(minutes=minutes))
    return xscan(fd, ids["健身房"], no), engine


@pytest.mark.parametrize("minutes, hours, left", [(40, 1, 5), (60, 1, 5), (61, 2, 4), (150, 3, 3)])
@pytest.mark.rule("R3")
def test_計費邊界_時數與剩餘次數(env, minutes, hours, left):
    res, engine = enter_then_exit_at(env, minutes)  # 剩 6，入場後 5
    assert res.status_code == 200, res.text
    j = res.json()
    assert (j["billable_hours"], j["ticket"]["remaining_uses"], j["shortfall_hours"]) == (hours, left, 0)
    assert j["deducted"] == hours - 1 and j["stay_minutes"] == minutes
    (e,) = rows(engine, "SELECT * FROM entry")
    assert e["exit_at"] == NOW + timedelta(minutes=minutes)
    assert remaining(engine) == [left]


def test_離場成功_回應內容與人數減一(env):
    res, engine = enter_then_exit_at(env, 40)
    j = res.json()
    assert j["exit_at"] == "2026-11-05T10:40:00+08:00" and j["entry_at"] == "2026-11-05T10:00:00+08:00"
    assert (j["venue_name"], j["occupancy"]) == ("健身房", 0) and j["capacity"] == 10


@pytest.mark.rule("R3")
def test_次數不足_扣到0_回報還差小時(env):
    res, engine = enter_then_exit_at(env, 150, remaining_uses=2)  # 入場後剩 1，需再扣 2
    j = res.json()
    assert res.status_code == 200
    assert (j["deducted"], j["shortfall_hours"], j["ticket"]["remaining_uses"]) == (1, 1, 0)
    assert remaining(engine) == [0]


@pytest.mark.rule("R3")
def test_離場加扣用入場時的那張票_不重選(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=6)  # 較早建立，入場時選用這張
    give(engine, ids, remaining=9)  # 另一張同場地的票，離場不得被動到
    assert scan(fd, ids["健身房"], no).status_code == 201
    assert remaining(engine) == [5, 9]
    fd = jump(app, NOW + timedelta(minutes=150))
    res = xscan(fd, ids["健身房"], no)
    assert res.status_code == 200, res.text
    assert (res.json()["deducted"], res.json()["ticket"]["remaining_uses"]) == (2, 3)
    assert remaining(engine) == [3, 9]


@pytest.mark.rule("R3")
def test_單次票_入場後已0_回報還差小時(env):
    res, engine = enter_then_exit_at(env, 150, kind="single", remaining_uses=1)
    j = res.json()
    assert (j["deducted"], j["shortfall_hours"], j["ticket"]["remaining_uses"]) == (0, 2, 0)


@pytest.mark.rule("R12")
def test_月票_不扣次_不顯示差額(env):
    res, engine = enter_then_exit_at(env, 150, kind="monthly", remaining_uses=None)
    j = res.json()
    assert (j["deducted"], j["shortfall_hours"], j["ticket"]["remaining_uses"]) == (0, 0, None)
    assert remaining(engine) == [None]


@pytest.mark.rule("R3")
def test_提早離場不退次數(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    scan(fd, ids["健身房"], no)
    assert xscan(fd, ids["健身房"], no).json()["ticket"]["remaining_uses"] == 2  # 同一刻離場
    assert remaining(engine) == [2]


def test_離場後重新入場_建立第二筆entry(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], no).status_code == 201
    assert xscan(fd, ids["健身房"], no).status_code == 200
    assert scan(fd, ids["健身房"], no).status_code == 201
    es = rows(engine, "SELECT * FROM entry ORDER BY id")
    assert len(es) == 2 and es[0]["exit_at"] is not None and es[1]["exit_at"] is None
    assert remaining(engine) == [1]


@pytest.mark.rule("R4")
def test_離場釋出名額_另一位可入場(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 2)
    give(engine, ids, kind="monthly", remaining=None)
    new_member(engine, ids, "健身房", 1, inside=True)
    other = new_member(engine, ids, "健身房", 2)
    assert scan(fd, ids["健身房"], no).status_code == 201  # 2／2
    assert scan(fd, ids["健身房"], other).json()["error"]["code"] == "VENUE_FULL"
    j = xscan(fd, ids["健身房"], no).json()
    assert j["occupancy"] == 1
    assert scan(fd, ids["健身房"], other).status_code == 201


def test_無在場紀錄_NO_ENTRY_RECORD(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    res = xscan(fd, ids["健身房"], no)  # 從未入場
    assert res.status_code == 404 and res.json()["error"]["code"] == "NO_ENTRY_RECORD" and res.json()["error"]["message"] == "查無在場紀錄"
    scan(fd, ids["健身房"], no)
    xscan(fd, ids["健身房"], no)
    assert xscan(fd, ids["健身房"], no).json()["error"]["code"] == "NO_ENTRY_RECORD"  # 已離場


def test_他場地的紀錄不受影響(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, venue="泳池", remaining=3)
    assert scan(fd, ids["泳池"], no).status_code == 201
    res = xscan(fd, ids["健身房"], no)
    assert res.status_code == 404 and res.json()["error"]["code"] == "NO_ENTRY_RECORD"
    assert rows(engine, "SELECT exit_at FROM entry") == [{"exit_at": None}] and remaining(engine) == [2]


def test_閉館與維修中仍可離場(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, kind="monthly", remaining=None)
    scan(fd, ids["健身房"], no)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status='maintenance' WHERE id=:v"), {"v": ids["健身房"]})
    fd = jump(app, NOW.replace(hour=23))  # 已過 22:00 閉館
    res = xscan(fd, ids["健身房"], no)
    assert res.status_code == 200 and res.json()["exit_at"] == "2026-11-05T23:00:00+08:00"


def test_時鐘倒退_離場時間取入場時間_計1小時_不回500(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    scan(fd, ids["健身房"], no)
    fd = jump(app, NOW - timedelta(hours=3))
    res = xscan(fd, ids["健身房"], no)
    assert res.status_code == 200, res.text
    j = res.json()
    assert (j["exit_at"], j["stay_minutes"], j["billable_hours"], j["deducted"]) == (j["entry_at"], 0, 1, 0)
    assert remaining(engine) == [2]


@pytest.mark.parametrize("member_no, venue", [("M999999", "健身房"), (None, None), (None, "羽球場A")])
def test_會員或場地不存在_404_NOT_FOUND(env, member_no, venue):
    app, engine, ids, no, fd = base(env)
    res = xscan(fd, 999999 if venue is None else ids[venue], member_no or no)
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_更新exit_at前拋錯_整筆回滾_不扣次(env, monkeypatch):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=6)
    scan(fd, ids["健身房"], no)
    from app.modules.access import repository as repo

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(repo, "close_entry", boom)
    app.state.clock.set(NOW + timedelta(hours=3))
    fd = TestClient(app, raise_server_exceptions=False)
    assert fd.post("/api/v1/auth/staff/login", json={"username": "front_desk", "password": PW}).status_code == 200
    assert xscan(fd, ids["健身房"], no).status_code == 500
    assert remaining(engine) == [5] and rows(engine, "SELECT exit_at FROM entry") == [{"exit_at": None}]
