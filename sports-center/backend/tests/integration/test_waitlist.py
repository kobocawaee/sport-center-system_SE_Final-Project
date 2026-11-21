"""Story 8.4：額滿候補（POST /sessions/{id}/waitlist）、順位、GET /sessions 會員新欄位、候補截止 job。"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from app.platform.scheduler import run_due_jobs
from tests.integration.test_courses import add_session, client, env  # noqa: F401
from tests.integration.test_enrollment import (  # noqa: F401
    NOW, SESSIONS, START, TZ, add_member, login, pay, rows, seed_enrollment, setup,
)

pytestmark = pytest.mark.integration
START_AT = datetime(2026, 11, 8, 10, 0, tzinfo=TZ)


def wl(c, sid):
    return c.post(f"{SESSIONS}/{sid}/waitlist")


def fill(engine, sid, n=2):
    """把場次（名額 2）坐滿。"""
    return [seed_enrollment(engine, add_member(engine, f"f{i}@x.com"), sid, "enrolled") for i in range(n)]


def member_id(engine, email="m@x.com"):
    return rows(engine, "SELECT id FROM member WHERE email=:e", e=email)[0]["id"]


@pytest.mark.rule("R5")
def test_額滿加入候補_順位1_無付款(env):
    app, engine, _, _, sid, m = setup(env)
    fill(engine, sid)
    res = wl(m, sid)
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["session_id"], body["status"], body["position"]) == (sid, "waitlisted", 1)
    (e,) = rows(engine, "SELECT * FROM enrollment WHERE status='waitlisted'")
    assert e["id"] == body["enrollment_id"] and e["amount_payable"] is None and e["member_id"] == member_id(engine)
    assert e["enrolled_at"] == NOW
    assert rows(engine, "SELECT * FROM payment") == []


def test_兩人先後加入_順位1_2_清單各自顯示(env):
    app, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    add_member(engine, "o@x.com")
    assert wl(m, sid).json()["position"] == 1
    c2 = login(app, "o@x.com")
    assert wl(c2, sid).json()["position"] == 2
    assert m.get(SESSIONS).json()[0]["my_waitlist_position"] == 1
    assert c2.get(SESSIONS).json()[0]["my_waitlist_position"] == 2


def test_候補順位依enrolled_at再依id(env):
    app, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    a, b = add_member(engine, "a@x.com"), add_member(engine, "b@x.com")
    with engine.begin() as c:  # 同一個 enrolled_at：以 id 決勝
        for mem in (a, b):
            c.execute(text("INSERT INTO enrollment(member_id,session_id,status,enrolled_at) VALUES (:m,:s,'waitlisted',:t)"),
                      {"m": mem, "s": sid, "t": NOW})
    assert login(app, "a@x.com").get(SESSIONS).json()[0]["my_waitlist_position"] == 1
    assert login(app, "b@x.com").get(SESSIONS).json()[0]["my_waitlist_position"] == 2
    assert wl(m, sid).json()["position"] == 3


def test_尚有名額_422_SESSION_NOT_FULL_無列(env):
    _, engine, *_, sid, m = setup(env)
    seed_enrollment(engine, add_member(engine, "a@x.com"), sid, "enrolled")
    res = wl(m, sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_NOT_FULL"
    assert len(rows(engine, "SELECT * FROM enrollment")) == 1


@pytest.mark.parametrize(
    "delta,ok", [(timedelta(hours=2, minutes=1), True), (timedelta(hours=2), False), (timedelta(hours=1), False)]
)
@pytest.mark.rule("R5")
def test_截止邊界_2h01m成功_剛好2h與以內_WAITLIST_CLOSED(env, delta, ok):
    app, engine, *_, sid, _ = setup(env)
    fill(engine, sid)
    app.state.clock = FixedClock(START_AT - delta)
    res = wl(client(app, "member"), sid)
    if ok:
        assert res.status_code == 200 and res.json()["position"] == 1
    else:
        assert res.status_code == 422 and res.json()["error"]["code"] == "WAITLIST_CLOSED"
        assert res.json()["error"]["details"]["waitlist_cutoff_hours"] == 2
        assert rows(engine, "SELECT * FROM enrollment WHERE status='waitlisted'") == []


@pytest.mark.rule("R5")
def test_截止小時為3_邊界隨參數改變(env):
    app, engine, *_, sid, _ = setup(env)
    fill(engine, sid)
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='3' WHERE param_key='waitlist_cutoff_hours'"))
    try:
        app.state.clock = FixedClock(START_AT - timedelta(hours=2, minutes=30))
        res = wl(client(app, "member"), sid)
        assert res.status_code == 422 and res.json()["error"]["details"]["waitlist_cutoff_hours"] == 3
        app.state.clock = FixedClock(START_AT - timedelta(hours=3, minutes=1))
        assert wl(client(app, "member"), sid).status_code == 200
    finally:
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='2' WHERE param_key='waitlist_cutoff_hours'"))


def _suspend(engine, mem):
    with engine.begin() as c:
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": mem, "n": NOW},
        )


@pytest.mark.rule("R7")
def test_停權中加入候補_422_SUSPENDED(env):
    _, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    _suspend(engine, member_id(engine))
    res = wl(m, sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SUSPENDED"
    assert rows(engine, "SELECT * FROM enrollment WHERE status='waitlisted'") == []


def test_停權前已候補_維持有效_清單仍顯示順位(env):
    _, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    assert wl(m, sid).status_code == 200
    _suspend(engine, member_id(engine))
    assert rows(engine, "SELECT status FROM enrollment WHERE status='waitlisted'") == [{"status": "waitlisted"}]
    assert m.get(SESSIONS).json()[0]["my_waitlist_position"] == 1


@pytest.mark.parametrize("status", ["enrolled", "waitlisted", "pending_payment", "attended", "absent"])
def test_重複_409_ALREADY_ENROLLED(env, status):
    _, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    seed_enrollment(engine, member_id(engine), sid, status)
    res = wl(m, sid)
    assert res.status_code == 409 and res.json()["error"]["code"] == "ALREADY_ENROLLED"


def test_重複加入候補_第二次409(env):
    _, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    assert wl(m, sid).status_code == 200
    assert wl(m, sid).json()["error"]["code"] == "ALREADY_ENROLLED"
    assert len(rows(engine, "SELECT * FROM enrollment WHERE status='waitlisted'")) == 1


def test_課程下架_場次停課_已開始(env):
    app, engine, _, c, sid, m = setup(env)
    fill(engine, sid)
    client(app, "ops_manager").patch(f"/api/v1/courses/{c['id']}", json={"status": "inactive"})
    assert wl(m, sid).json()["error"]["code"] == "COURSE_INACTIVE"
    client(app, "ops_manager").patch(f"/api/v1/courses/{c['id']}", json={"status": "active"})
    with engine.begin() as conn:
        conn.execute(text("UPDATE course_session SET status='cancelled'"))
    assert wl(m, sid).json()["error"]["code"] == "SESSION_NOT_OPEN"
    with engine.begin() as conn:
        conn.execute(text("UPDATE course_session SET status='open'"))
    app.state.clock = FixedClock(START_AT)
    res = wl(client(app, "member"), sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_STARTED"


def test_場次不存在_404(env):
    *_, m = setup(env)
    assert wl(m, 999999).status_code == 404


@pytest.mark.parametrize("who,status", [("front_desk", 403), ("coach", 403), ("ops_manager", 403), ("guest", 401)])
def test_員工與訪客被擋(env, who, status):
    app, engine, *_, sid, _ = setup(env)
    fill(engine, sid)
    assert wl(client(app, who), sid).status_code == status
    assert rows(engine, "SELECT * FROM enrollment WHERE status='waitlisted'") == []


def test_會員清單新欄位_額滿開放候補_有名額為false(env):
    app, engine, *_, sid, m = setup(env)
    (s,) = m.get(SESSIONS).json()
    assert (s["waitlist_open"], s["my_waitlist_position"], s["waitlist_cutoff_hours"]) == (False, None, 2)
    fill(engine, sid)
    (s,) = m.get(SESSIONS).json()
    assert s["remaining_seats"] == 0 and s["waitlist_open"] is True and s["my_waitlist_position"] is None


def test_會員清單_額滿但已在截止內_waitlist_open為false(env):
    app, engine, *_, sid, _ = setup(env)
    fill(engine, sid)
    app.state.clock = FixedClock(START_AT - timedelta(hours=2))
    (s,) = client(app, "member").get(SESSIONS).json()
    assert s["remaining_seats"] == 0 and s["waitlist_open"] is False


@pytest.mark.parametrize("status", ["enrolled", "pending_payment", "waitlisted", "attended", "absent"])
def test_已有有效報名者_already_enrolled為true_waitlist_open維持spec定義(env, status):
    app, engine, *_, sid, m = setup(env)
    fill(engine, sid, 1)
    seed_enrollment(engine, member_id(engine), sid, status)
    seed_enrollment(engine, add_member(engine, "z@x.com"), sid, "enrolled") if status == "waitlisted" else None
    (s,) = m.get(SESSIONS).json()
    assert s["remaining_seats"] == 0 and s["waitlist_open"] is True and s["already_enrolled"] is True
    assert s["my_enrollment_status"] == status


def test_沒有報名者_already_enrolled為false(env):
    app, engine, *_, sid, m = setup(env)
    fill(engine, sid, 1)
    (s,) = m.get(SESSIONS).json()
    assert s["already_enrolled"] is False and s["my_enrollment_status"] is None


def test_管理分支不帶會員新欄位(env):
    app, engine, *_, sid, _ = setup(env)
    (s,) = client(app, "ops_manager").get(SESSIONS).json()
    assert s["waitlist_open"] is None and s["my_waitlist_position"] is None and s["waitlist_cutoff_hours"] is None
    assert s["already_enrolled"] is None


# ---- 截止 job ----


def _job(result):
    return next(j for j in result.jobs if j.name == "cancel_waitlist_at_cutoff")


def _two_waiting(engine, sid):
    fill(engine, sid)  # 額滿：否則 8.6 的補掃 job 會把候補者遞補
    a, b = add_member(engine, "a@x.com"), add_member(engine, "b@x.com")
    seed_enrollment(engine, a, sid, "waitlisted", None)
    seed_enrollment(engine, b, sid, "waitlisted", None)
    return a, b


def _notes(engine):
    return rows(engine, "SELECT member_id, content FROM notification WHERE event_type='waitlist_cancelled' ORDER BY id")


@pytest.mark.rule("R5")
def test_job_截止前1秒不動_截止當秒全部取消_通知無退款無違規(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    a, b = _two_waiting(engine, sid)
    r = _job(run_due_jobs(START_AT - timedelta(hours=2, seconds=1), engine))  # 07:59:59
    assert (r.processed, r.failed) == (0, 0)
    assert {x["status"] for x in rows(engine, "SELECT status FROM enrollment WHERE member_id IN (:a, :b)", a=a, b=b)} == {"waitlisted"} and _notes(engine) == []
    r = _job(run_due_jobs(START_AT - timedelta(hours=2), engine))  # 08:00:00
    assert (r.processed, r.failed) == (2, 0)
    assert {x["status"] for x in rows(engine, "SELECT status FROM enrollment WHERE member_id IN (:a, :b)", a=a, b=b)} == {"cancelled"}
    notes = _notes(engine)
    assert sorted(n["member_id"] for n in notes) == sorted([a, b]) and all("瑜珈入門" in n["content"] for n in notes)
    assert rows(engine, "SELECT * FROM payment") == [] and rows(engine, "SELECT * FROM violation") == []


def test_job_冪等_再跑無副作用(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    _two_waiting(engine, sid)
    now = START_AT - timedelta(hours=1)
    assert _job(run_due_jobs(now, engine)).processed == 2
    again = _job(run_due_jobs(now, engine))
    assert (again.processed, again.failed) == (0, 0) and len(_notes(engine)) == 2


def test_job_只處理候補_enrolled與pending不動(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    seed_enrollment(engine, add_member(engine, "a@x.com"), sid, "enrolled")
    seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "pending_payment")
    assert _job(run_due_jobs(START_AT - timedelta(hours=1), engine)).processed == 0


def test_job_截止小時為3_截止點隨之改變(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    _two_waiting(engine, sid)
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='3' WHERE param_key='waitlist_cutoff_hours'"))
    try:
        assert _job(run_due_jobs(START_AT - timedelta(hours=3, seconds=1), engine)).processed == 0
        assert _job(run_due_jobs(START_AT - timedelta(hours=3), engine)).processed == 2
    finally:
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='2' WHERE param_key='waitlist_cutoff_hours'"))


def test_job_已登記一次(env):
    from app.platform.scheduler import registry

    assert [j.name for j in registry.jobs()].count("cancel_waitlist_at_cutoff") == 1
