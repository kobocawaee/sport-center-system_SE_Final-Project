"""Story 8.9：GET /enrollments/me（只回本人、順位派生、待繳費期限、可退金額、權限）。"""
from datetime import timedelta

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_courses import add_session, client, env  # noqa: F401
from tests.integration.test_enrollment import NOW, add_member, login, rows, seed_enrollment, setup
from tests.integration.test_cancel_enrollment import START_AT, cancel, me

pytestmark = pytest.mark.integration
URL = "/api/v1/enrollments/me"


def set_deadline(engine, eid):
    with engine.begin() as c:
        c.execute(text("UPDATE enrollment SET payment_deadline = :d WHERE id = :i"), {"d": NOW + timedelta(hours=2), "i": eid})


def test_只回本人五筆_欄位依狀態(env):
    app, engine, ids, _, sid, m = setup(env)
    c2 = add_session(engine, rows(engine, "SELECT id FROM course")[0]["id"], ids["c01"], ids["韻律教室"], "'2026-11-09 10:00+08'::timestamptz")
    c3 = add_session(engine, rows(engine, "SELECT id FROM course")[0]["id"], ids["c01"], ids["韻律教室"], "'2026-11-10 10:00+08'::timestamptz")
    c4 = add_session(engine, rows(engine, "SELECT id FROM course")[0]["id"], ids["c01"], ids["韻律教室"], "'2026-11-11 10:00+08'::timestamptz")
    c5 = add_session(engine, rows(engine, "SELECT id FROM course")[0]["id"], ids["c01"], ids["韻律教室"], "'2026-11-12 10:00+08'::timestamptz")
    mine, other = me(engine), add_member(engine, "b@x.com")
    seed_enrollment(engine, other, sid, "waitlisted", None)  # 他人排在前面
    seed_enrollment(engine, mine, sid, "waitlisted", None)
    e_pending = seed_enrollment(engine, mine, c2, "pending_payment", 400)
    set_deadline(engine, e_pending)
    seed_enrollment(engine, mine, c3, "enrolled", 400)
    seed_enrollment(engine, mine, c4, "attended", 400)
    seed_enrollment(engine, mine, c5, "cancelled", 400)
    body = m.get(URL).json()
    assert len(body) == 5
    by = {r["status"]: r for r in body}
    assert by["waitlisted"]["waitlist_position"] == 2
    assert by["pending_payment"]["payment_deadline"] and by["pending_payment"]["server_now"]
    for st in ("enrolled", "attended", "cancelled", "waitlisted"):
        assert by[st]["payment_deadline"] is None and by[st]["server_now"] is None
    assert [r["session"]["id"] for r in body] == [c5, c4, c3, c2, sid]  # 場次由新到舊
    assert by["pending_payment"]["refundable_amount"] is None and by["waitlisted"]["refundable_amount"] is None
    assert by["enrolled"]["refundable_amount"] == 400
    assert [r["cancellable"] for r in body] == [False, False, True, True, True]


def test_順位前移(env):
    app, engine, _, _, sid, m = setup(env)
    other = add_member(engine, "b@x.com")
    e_other = seed_enrollment(engine, other, sid, "waitlisted", None)
    seed_enrollment(engine, me(engine), sid, "waitlisted", None)
    assert m.get(URL).json()[0]["waitlist_position"] == 2
    assert cancel(login(app, "b@x.com"), e_other).status_code == 200
    assert m.get(URL).json()[0]["waitlist_position"] == 1


def test_可退金額界線與已開始不可取消(env):
    app, engine, _, _, sid, _ = setup(env)
    seed_enrollment(engine, me(engine), sid, "enrolled", 400)
    app.state.clock = FixedClock(START_AT - timedelta(hours=24))
    m = login(app, "m@x.com")
    assert m.get(URL).json()[0]["refundable_amount"] == 400
    app.state.clock = FixedClock(START_AT - timedelta(hours=24) + timedelta(seconds=1))
    m = login(app, "m@x.com")
    assert m.get(URL).json()[0]["refundable_amount"] == 0
    app.state.clock = FixedClock(START_AT)
    m = login(app, "m@x.com")
    assert m.get(URL).json()[0]["cancellable"] is False


def test_無報名回空陣列(env):
    *_, m = setup(env)
    assert m.get(URL).json() == []


def test_訪客401_員工403(env):
    app, *_ = env
    assert client(app, "guest").get(URL).status_code == 401
    assert client(app, "ops_manager").get(URL).status_code == 403
