"""Story 4.9：場地點交端點、候選查詢與「使用中／已完成」job。"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.domain.reservation_rules import check_checkin_window, checkin_window
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.scheduler import run_due_jobs
from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    TZ, at, book, client, code, env, mid, seed_reservation, vid,
)

pytestmark = pytest.mark.integration
DAY = "2026-11-05"
CAND = "/api/v1/counter/checkin-candidates"


def _rid(engine, hour=19):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM reservation WHERE start_at = :s ORDER BY id DESC"), {"s": at(DAY, hour)}).scalar_one()


def _status(engine, rid):
    with engine.connect() as c:
        return c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()


def _member_no(engine, email="m@x.com"):
    with engine.connect() as c:
        return c.execute(text("SELECT member_no FROM member WHERE email=:e"), {"e": email}).scalar_one()


def _checkin(app, rid, now, who="front_desk"):
    app.state.clock = FixedClock(now)
    return client(app, who).post(f"/api/v1/reservations/{rid}/check-in")


# ---- 純函式 ----
def test_時間窗純函式_兩端含():
    start = datetime(2026, 11, 5, 19, 0, tzinfo=TZ)
    ws, we = checkin_window(start, 15)
    assert (ws.hour, ws.minute, we.hour, we.minute) == (18, 45, 19, 15)
    check_checkin_window(start, ws, 15)
    check_checkin_window(start, we, 15)
    with pytest.raises(DomainError) as e:
        check_checkin_window(start, ws - timedelta(seconds=1), 15)
    assert e.value.details["reason"] == "too_early"


# ---- 點交 ----
@pytest.mark.parametrize(
    "h,m,s,ok,reason",
    [(18, 44, 59, False, "too_early"), (18, 45, 0, True, None), (19, 15, 0, True, None), (19, 15, 1, False, "too_late")],
)
def test_時間窗邊界(env, h, m, s, ok, reason):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    rid = _rid(engine)
    res = _checkin(app, rid, datetime(2026, 11, 5, h, m, s, tzinfo=TZ))
    if ok:
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "in_use" and _status(engine, rid) == "in_use"
    else:
        assert res.status_code == 422 and code(res) == "CHECKIN_WINDOW_CLOSED"
        d = res.json()["error"]["details"]
        assert d["reason"] == reason and d["window_start"].startswith("2026-11-05T18:45:00") and d["window_end"].startswith("2026-11-05T19:15:00")
        assert _status(engine, rid) == "confirmed"


def test_兩小時預約以開始時間計算(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19, hours=2)
    rid = _rid(engine)
    res = _checkin(app, rid, at(DAY, 19, 16))
    assert res.status_code == 422 and code(res) == "CHECKIN_WINDOW_CLOSED"
    assert _status(engine, rid) == "confirmed"


@pytest.mark.parametrize("status", ["pending_payment", "cancelled", "in_use", "completed", "no_show"])
def test_非已確認回RESERVATION_NOT_CONFIRMED(env, status):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19, status=status,
                     deadline=at("2026-11-06", 10) if status == "pending_payment" else None,
                     reason="member_cancelled" if status == "cancelled" else None)
    rid = _rid(engine)
    res = _checkin(app, rid, at(DAY, 19))
    assert res.status_code == 422 and code(res) == "RESERVATION_NOT_CONFIRMED"
    assert res.json()["error"]["details"]["reservation_status"] == status
    assert _status(engine, rid) == status


def test_已過時間窗仍confirmed_維持confirmed(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    rid = _rid(engine)
    res = _checkin(app, rid, at(DAY, 19, 16))
    assert res.status_code == 422 and code(res) == "CHECKIN_WINDOW_CLOSED"
    assert res.json()["error"]["details"]["reason"] == "too_late" and _status(engine, rid) == "confirmed"


def test_預約不存在404(env):
    app, _ = env
    res = _checkin(app, 999999, at(DAY, 19))
    assert res.status_code == 404 and code(res) == "NOT_FOUND"


def test_使用中仍占時段(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-05", 19)
    assert _checkin(app, _rid(engine), at(DAY, 19)).status_code == 200
    app.state.clock = FixedClock(at(DAY, 10))
    res = book(app, engine, who="o@x.com", day=DAY, hour=19)
    assert res.status_code == 409 and code(res) == "RESERVATION_OVERLAP"


# ---- 候選 ----
def test_候選清單含時間窗與in_window(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 15, status="cancelled", reason="member_cancelled")
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-06", 19)
    app.state.clock = FixedClock(at(DAY, 18, 45))
    res = client(app, "front_desk").get(CAND, params={"member_no": _member_no(engine).lower()})
    assert res.status_code == 200, res.text
    b = res.json()
    assert b["member"]["member_no"] == _member_no(engine) and len(b["candidates"]) == 1
    c = b["candidates"][0]
    assert c["in_window"] is True and c["venue"]["name"] == "羽球場A"
    assert c["window_start"].startswith("2026-11-05T18:45") and c["window_end"].startswith("2026-11-05T19:15")
    app.state.clock = FixedClock(at(DAY, 10))
    res = client(app, "front_desk").get(CAND, params={"member_no": _member_no(engine)})
    assert res.json()["candidates"][0]["in_window"] is False


@pytest.mark.parametrize(
    "hour, minute, second, expected",
    [(18, 44, 59, False), (18, 45, 0, True), (19, 15, 0, True), (19, 15, 1, False)],
)
def test_候選清單in_window邊界與點交時間窗一致(env, hour, minute, second, expected):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    app.state.clock = FixedClock(at(DAY, hour, minute).replace(second=second))
    res = client(app, "front_desk").get(CAND, params={"member_no": _member_no(engine)})
    assert res.status_code == 200, res.text
    assert res.json()["candidates"][0]["in_window"] is expected


def test_當日無已確認預約404(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-06", 19)
    res = client(app, "front_desk").get(CAND, params={"member_no": _member_no(engine)})
    assert res.status_code == 404 and code(res) == "NO_CHECKIN_CANDIDATE"
    assert res.json()["error"]["message"] == "查無可點交的場地預約"


def test_會員編號不存在404(env):
    app, _ = env
    res = client(app, "front_desk").get(CAND, params={"member_no": "M999999"})
    assert res.status_code == 404 and code(res) == "NOT_FOUND"


@pytest.mark.parametrize("who", ["guest", "m@x.com", "sys_admin"])
def test_權限_不回資料(env, who):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    rid = _rid(engine)
    res = client(app, who).post(f"/api/v1/reservations/{rid}/check-in")
    assert res.status_code == (401 if who == "guest" else 403) and "id" not in res.json()
    res = client(app, who).get(CAND, params={"member_no": _member_no(engine)})
    assert res.status_code == (401 if who == "guest" else 403) and "candidates" not in res.json()
    assert _status(engine, rid) == "confirmed"


# ---- complete job ----
def _job(result):
    return next(j for j in result.jobs if j.name == "complete_finished_reservations")


def test_使用中到結束時間改已完成_冪等_仍占時段(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19, status="in_use")
    rid = _rid(engine)
    assert _job(run_due_jobs(at(DAY, 19, 59).replace(second=59), engine)).processed == 0
    assert _status(engine, rid) == "in_use"
    assert _job(run_due_jobs(at(DAY, 20), engine)).processed == 1
    assert _status(engine, rid) == "completed"
    again = _job(run_due_jobs(at(DAY, 20, 1), engine))
    assert (again.processed, again.failed) == (0, 0) and _status(engine, rid) == "completed"
    app.state.clock = FixedClock(at(DAY, 10))
    res = book(app, engine, who="o@x.com", day=DAY, hour=19)
    assert res.status_code == 409 and code(res) == "RESERVATION_OVERLAP"


def test_job只處理使用中(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 22, status="confirmed")  # 22 點才開始；tick 取 21:00，不會被未到場 job（Story 7.1）處理
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 11, status="pending_payment", deadline=at("2026-11-06", 10))
    assert _job(run_due_jobs(at(DAY, 21), engine)).processed == 0
    with engine.connect() as c:
        assert [r[0] for r in c.execute(text("SELECT status FROM reservation ORDER BY id")).all()] == ["confirmed", "pending_payment"]
