"""Story 8.8：課程點名（POST /sessions/{id}/roll-call）。"""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_courses import client, env  # noqa: F401
from tests.integration.test_enrollment import add_member, rows, seed_enrollment, setup
from tests.integration.test_suspension import minutes, rec, suspensions
from tests.integration.test_violations import revoke

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
START = "'2026-11-08 10:00+08'::timestamptz"


def at(app, *hm, day=8):
    app.state.clock = FixedClock(datetime(2026, 11, day, *hm, tzinfo=TZ))


def call(app, sid, *marks, who="c01"):
    return client(app, who).post(f"/api/v1/sessions/{sid}/roll-call", json={"marks": [{"enrollment_id": e, "result": r} for e, r in marks]})


def one(env_):
    app, engine, ids, _, sid, _ = setup(env_, start=START)
    m = add_member(engine, "a@x.com")
    return app, engine, ids, sid, m, seed_enrollment(engine, m, sid, "enrolled")


def violations(engine):
    return rows(engine, "SELECT * FROM violation ORDER BY id")


def test_窗口_開始前30分鐘整點才開放(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 9, 29, 59)
    r = call(app, sid, (e, "attended"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "ROLL_CALL_NOT_OPEN"
    at(app, 9, 30, 0)
    assert call(app, sid, (e, "attended")).status_code == 200


def test_窗口_當日23_59_59仍可_隔日0點截止(env):
    app, engine, ids, sid, m, e = one(env)
    app.state.clock = FixedClock(datetime(2026, 11, 8, 23, 59, 59, tzinfo=TZ))
    assert call(app, sid, (e, "attended")).status_code == 200
    app.state.clock = FixedClock(datetime(2026, 11, 9, 0, 0, 0, tzinfo=TZ))
    r = call(app, sid, (e, "absent"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "ROLL_CALL_CLOSED"


@pytest.mark.rule("R7")
def test_標缺席_記違規並通知(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    assert call(app, sid, (e, "absent")).json() == {"session_id": sid, "revoked_enrollment_ids": []}
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "absent"
    (v,) = violations(engine)
    assert (v["member_id"], v["source_type"], v["source_id"], v["reason"], v["revoked"]) == (m, "enrollment", e, "absent", False)
    assert rows(engine, "SELECT count(*) AS n FROM notification WHERE event_type='violation_recorded'")[0]["n"] == 1


def test_標出席_不記違規(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    assert call(app, sid, (e, "attended")).status_code == 200
    assert violations(engine) == []


def test_缺席改出席_撤銷違規_回revoked_ids_再改回缺席新增一筆(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    call(app, sid, (e, "absent"))
    assert call(app, sid, (e, "attended")).json()["revoked_enrollment_ids"] == [e]
    (v,) = violations(engine)
    assert v["revoked"] and v["revoke_reason"] == "點名更正" and v["revoked_by"] == ids["c01"]
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "attended"
    call(app, sid, (e, "absent"))
    assert [x["revoked"] for x in violations(engine)] == [True, False]


def test_回應只含被更正者(env):
    app, engine, ids, sid, m, e = one(env)
    e2 = seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "enrolled")
    at(app, 10, 0)
    call(app, sid, (e, "absent"))
    assert call(app, sid, (e, "attended"), (e2, "absent")).json()["revoked_enrollment_ids"] == [e]


def test_重送相同結果_不新增違規(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    call(app, sid, (e, "absent"))
    assert call(app, sid, (e, "absent")).status_code == 200
    assert len(violations(engine)) == 1


@pytest.mark.parametrize("st", ["cancelled", "waitlisted", "pending_payment"])
def test_不可點名的狀態_整筆回滾(env, st):
    app, engine, ids, sid, m, e = one(env)
    bad = seed_enrollment(engine, add_member(engine, "z@x.com"), sid, st)
    at(app, 10, 0)
    r = call(app, sid, (e, "absent"), (bad, "attended"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "ENROLLMENT_NOT_ROLLCALLABLE"
    assert rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=e)[0]["status"] == "enrolled"
    assert violations(engine) == []


def test_未點名者維持enrolled_不記點(env):
    app, engine, ids, sid, m, e = one(env)
    e2 = seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "enrolled")
    at(app, 23, 59, 59)
    assert call(app, sid, (e2, "attended")).status_code == 200  # 只標一位，另一位不動
    st = {r["id"]: r["status"] for r in rows(engine, "SELECT id, status FROM enrollment")}
    assert st == {e: "enrolled", e2: "attended"}
    assert violations(engine) == []


def test_他場次的報名_404(env):
    app, engine, ids, sid, m, e = one(env)
    other = seed_enrollment(engine, add_member(engine, "o@x.com"), sid, "enrolled")
    from tests.integration.test_courses import add_session
    s2 = add_session(engine, rows(engine, "SELECT course_id FROM course_session")[0]["course_id"], ids["c01"], ids["韻律教室"], "'2026-11-08 14:00+08'::timestamptz")
    at(app, 10, 0)
    assert call(app, s2, (other, "absent")).status_code == 404


def test_重複id與空marks_驗證錯誤400(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    assert call(app, sid, (e, "absent"), (e, "attended")).status_code == 400
    assert client(app, "c01").post(f"/api/v1/sessions/{sid}/roll-call", json={"marks": []}).status_code == 400
    assert client(app, "c01").post(f"/api/v1/sessions/{sid}/roll-call", json={"marks": [{"enrollment_id": e, "result": "enrolled"}]}).status_code == 400


def test_已停課場次_422(env):
    app, engine, ids, sid, m, e = one(env)
    with engine.begin() as cn:
        from sqlalchemy import text
        cn.execute(text("UPDATE course_session SET status='cancelled'"))
    at(app, 10, 0)
    r = call(app, sid, (e, "absent"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "SESSION_NOT_OPEN"


def test_他人教練404_其他角色403_訪客401(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    assert call(app, sid, (e, "absent"), who="c02").status_code == 404
    assert call(app, 999999, (e, "absent")).status_code == 404
    for who in ["member", "front_desk", "ops_manager", "sys_admin"]:
        assert call(app, sid, (e, "absent"), who=who).status_code == 403
    assert call(app, sid, (e, "absent"), who="guest").status_code == 401


def test_名單roll_call_open旗標(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 9, 29, 59)
    assert client(app, "c01").get(f"/api/v1/sessions/{sid}/roster").json()["roll_call_open"] is False
    at(app, 9, 30)
    assert client(app, "c01").get(f"/api/v1/sessions/{sid}/roster").json()["roll_call_open"] is True
    at(app, 0, 0, day=9)
    assert client(app, "c01").get(f"/api/v1/sessions/{sid}/roster").json()["roll_call_open"] is False


def test_名單roll_call_open旗標_已停課場次為false(env):
    app, engine, ids, sid, m, e = one(env)
    with engine.begin() as cn:
        cn.execute(text("UPDATE course_session SET status='cancelled'"))
    at(app, 10, 0)  # 在窗口內，但場次已停課
    assert client(app, "c01").get(f"/api/v1/sessions/{sid}/roster").json()["roll_call_open"] is False


def test_缺席改出席_違規已被人工撤銷_不進revoked_ids(env):
    app, engine, ids, sid, m, e = one(env)
    at(app, 10, 0)
    call(app, sid, (e, "absent"))
    (v,) = violations(engine)
    assert revoke(app, v["id"]).status_code == 200  # 員工先人工撤銷
    r = call(app, sid, (e, "attended"))
    assert r.status_code == 200 and r.json()["revoked_enrollment_ids"] == []
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "attended"
    (v,) = violations(engine)
    assert v["revoke_reason"] == "申訴成立"  # 仍是員工撤銷的那一筆，沒被改寫


@pytest.mark.rule("R7")
def test_缺席改出席_撤銷達門檻的違規_停權依規則取消(env):
    app, engine, ids, sid, m, e = one(env)
    rec(engine, m, 100, minutes(0))  # 先有 2 點（時間早於點名），本次缺席成為第 3 點 → 停權
    rec(engine, m, 101, minutes(1))
    at(app, 10, 0)
    call(app, sid, (e, "absent"))
    assert [s["cancelled"] for s in suspensions(engine)] == [False]
    assert call(app, sid, (e, "attended")).json()["revoked_enrollment_ids"] == [e]
    assert [s["cancelled"] for s in suspensions(engine)] == [True]
