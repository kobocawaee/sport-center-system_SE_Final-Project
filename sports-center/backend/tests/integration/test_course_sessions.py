"""Story 8.2：課程場次排定（POST /courses/{id}/sessions）、清單（GET /sessions）與停課（POST /sessions/{id}/cancel）。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from tests.integration.test_courses import add_session, body, client, env, make, session_row  # noqa: F401

pytestmark = pytest.mark.integration
SESSIONS = "/api/v1/sessions"
TAIPEI = ZoneInfo("Asia/Taipei")
DAY = (datetime.now(TAIPEI) + timedelta(days=3)).date()
NEXT = DAY + timedelta(days=1)


def iso(day, hhmm: str, tz: str = "+08:00") -> str:
    return f"{day.isoformat()}T{hhmm}:00{tz}"


def slot(start: str, end: str, day=DAY) -> dict:
    return {"start_at": iso(day, start), "end_at": iso(day, end)}


def post(om, course_id, payload):
    return om.post(f"/api/v1/courses/{course_id}/sessions", json=payload)


def count(engine) -> int:
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM course_session")).scalar_one()


def test_排定成功_201_open_填入教練教室與日期(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = post(om, c["id"], slot("10:00", "11:00"))
    assert res.status_code == 201, res.text
    s = res.json()
    assert s["status"] == "open" and s["session_date"] == DAY.isoformat()
    assert (s["coach_id"], s["classroom_id"]) == (ids["c01"], ids["韻律教室"])
    assert s["course_name"] == "瑜珈入門" and s["classroom_name"] == "韻律教室"
    assert s["start_at"].endswith("+08:00") and s["start_at"].startswith(f"{DAY}T10:00:00")


def test_無時區視為台北時間_非整點可排(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = post(om, c["id"], {"start_at": f"{DAY}T09:15:00", "end_at": f"{DAY}T10:40:00"})
    assert res.status_code == 201 and res.json()["start_at"].startswith(f"{DAY}T09:15:00+08:00")


@pytest.mark.parametrize(
    "start,end,end_day",
    [("07:00", "08:00", DAY), ("21:30", "22:30", DAY), ("20:00", "09:00", NEXT)],
)
def test_超出營業時間或跨日_422(env, start, end, end_day):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = post(om, c["id"], {"start_at": iso(DAY, start), "end_at": iso(end_day, end)})
    assert res.status_code == 422 and res.json()["error"]["code"] == "OUTSIDE_OPENING_HOURS"
    assert res.json()["error"]["details"] == {"open_time": "08:00", "close_time": "22:00"}
    assert count(engine) == 0


def test_開始過去_422_SLOT_IN_PAST_結束不晚於開始_400(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    past = (datetime.now(TAIPEI) - timedelta(days=2)).date()
    res = post(om, c["id"], slot("10:00", "11:00", past))
    assert res.status_code == 422 and res.json()["error"]["code"] == "SLOT_IN_PAST"
    for payload in (slot("11:00", "11:00"), slot("11:00", "10:00")):
        res = post(om, c["id"], payload)
        assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
        assert res.json()["error"]["details"]["fields"][0]["field"] == "end_at"
        assert "11:00" not in res.text and "10:00" not in res.text  # 訊息不含輸入值
    assert count(engine) == 0


def test_一方無時區_結束不晚於開始_400(env):
    """naive 視為台北時間：開始 11:00（naive）、結束 02:00Z＝10:00 台北，須回 400 而非打到 CHECK 約束變 500。"""
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    payload = {"start_at": f"{DAY.isoformat()}T11:00:00", "end_at": f"{DAY.isoformat()}T02:00:00Z"}
    res = post(om, c["id"], payload)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert res.json()["error"]["details"]["fields"][0]["field"] == "end_at"
    assert count(engine) == 0


def test_非台北時區_UTC輸入換算成台北日期與時間(env):
    """02:00Z～03:00Z ＝ 台北 10:00～11:00，應成功且 session_date 為台北日期。"""
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    payload = {"start_at": iso(DAY, "02:00", "Z"), "end_at": iso(DAY, "03:00", "Z")}
    res = post(om, c["id"], payload)
    assert res.status_code == 201, res.text
    assert res.json()["start_at"].startswith(f"{DAY.isoformat()}T10:00")


@pytest.mark.parametrize("payload", [{}, {"start_at": "abc", "end_at": "def"}, {**slot("10:00", "11:00"), "x": 1}])
def test_欄位違規_400(env, payload):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = post(om, c["id"], payload)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_課程不存在_404_路徑越界_400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    assert post(om, 999, slot("10:00", "11:00")).status_code == 404
    assert post(om, 0, slot("10:00", "11:00")).status_code == 400


def test_同教室重疊409_頭尾相接成功(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    b = make(om, ids, name="進階", coach_id=ids["c02"])
    assert post(om, a["id"], slot("10:00", "11:00")).status_code == 201
    res = post(om, b["id"], slot("10:30", "11:30"))
    assert res.status_code == 409 and res.json()["error"]["code"] == "COURSE_SCHEDULE_CONFLICT"
    details = res.json()["error"]["details"]
    assert "context" not in details
    assert [(x["course_name"], x["reason"]) for x in details["sessions"]] == [("瑜珈入門", "classroom")]
    assert {"id", "start_at", "end_at"} <= set(details["sessions"][0])
    assert count(engine) == 1  # 衝突沒有留下殘列
    assert post(om, b["id"], slot("11:00", "12:00")).status_code == 201
    assert count(engine) == 2


def test_同教練他室重疊_409_原因coach(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    b = make(om, ids, name="小班", classroom_id=ids["小教室"], seat_limit=2)  # 同教練 c01、不同教室
    assert post(om, a["id"], slot("10:00", "11:00")).status_code == 201
    res = post(om, b["id"], slot("10:30", "11:30"))
    assert res.status_code == 409
    assert [x["reason"] for x in res.json()["error"]["details"]["sessions"]] == ["coach"]


def test_同課程自己的場次重疊也是409(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    assert post(om, a["id"], slot("10:00", "11:00")).status_code == 201
    res = post(om, a["id"], slot("10:30", "11:30"))
    assert res.status_code == 409
    assert {x["reason"] for x in res.json()["error"]["details"]["sessions"]} == {"coach", "classroom"}


def test_已停課時段可再排_EXCLUDE只作用於open(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    sid = post(om, a["id"], slot("10:00", "11:00")).json()["id"]
    assert om.post(f"{SESSIONS}/{sid}/cancel").status_code == 200
    assert post(om, a["id"], slot("10:00", "11:00")).status_code == 201


def test_下架課程與維修教室仍可排定(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    om.patch(f"/api/v1/courses/{a['id']}", json={"status": "inactive"})
    with engine.begin() as conn:
        conn.execute(text("UPDATE venue SET status = 'maintenance' WHERE id = :i"), {"i": ids["韻律教室"]})
    assert post(om, a["id"], slot("10:00", "11:00")).status_code == 201


def test_停課_cancelled_其他場次不變(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    s1 = post(om, a["id"], slot("10:00", "11:00")).json()["id"]
    s2 = post(om, a["id"], slot("12:00", "13:00")).json()["id"]
    res = om.post(f"{SESSIONS}/{s1}/cancel")
    assert res.status_code == 200 and res.json()["status"] == "cancelled" and res.json()["id"] == s1
    assert session_row(engine, s1)[2] == "cancelled" and session_row(engine, s2)[2] == "open"


def test_再停課409_不存在404_越界400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    sid = post(om, a["id"], slot("10:00", "11:00")).json()["id"]
    assert om.post(f"{SESSIONS}/{sid}/cancel").status_code == 200
    res = om.post(f"{SESSIONS}/{sid}/cancel")
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_ALREADY_CANCELLED"
    assert om.post(f"{SESSIONS}/99999/cancel").status_code == 404
    assert om.post(f"{SESSIONS}/0/cancel").status_code == 400


def _three(env):
    """課程 A：未來 open、未來 cancelled、已結束（開課但過去）各一；課程 B：一筆未來 open。"""
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    b = make(om, ids, name="進階", coach_id=ids["c02"], classroom_id=ids["小教室"])
    fut = "date_trunc('hour', now()) + interval '3 days'"
    s_open = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], fut)
    s_cancel = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], fut + " + interval '2 hours'", status="cancelled")
    s_ended = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], "date_trunc('hour', now()) - interval '3 days'")
    s_b = add_session(engine, b["id"], ids["c02"], ids["小教室"], fut)
    return om, a, b, (s_open, s_cancel, s_ended, s_b)


def test_清單_不帶參數回全部_依開始時間排序_不含人數(env):
    om, a, b, (s_open, s_cancel, s_ended, s_b) = _three(env)
    res = om.get(SESSIONS)
    assert res.status_code == 200
    rows = res.json()
    assert [r["id"] for r in rows][0] == s_ended and {r["id"] for r in rows} == {s_open, s_cancel, s_ended, s_b}
    starts = [r["start_at"] for r in rows]
    assert starts == sorted(starts)
    assert all(r["enrolled_count"] == 0 and r["waitlist_count"] == 0 for r in rows)  # Story 8.3：管理分支附人數
    row = next(r for r in rows if r["id"] == s_b)
    assert (row["course_name"], row["coach_name"], row["classroom_name"]) == ("進階", "教練二", "小教室")


@pytest.mark.parametrize(
    "param,expect",
    [("status=open", {"s_open", "s_b"}), ("status=cancelled", {"s_cancel"}), ("status=ended", {"s_ended"})],
)
def test_清單_status篩選(env, param, expect):
    om, a, b, (s_open, s_cancel, s_ended, s_b) = _three(env)
    names = {"s_open": s_open, "s_cancel": s_cancel, "s_ended": s_ended, "s_b": s_b}
    res = om.get(f"{SESSIONS}?{param}")
    assert res.status_code == 200
    assert {r["id"] for r in res.json()} == {names[n] for n in expect}


def test_清單_course_id與日期區間(env):
    om, a, b, (s_open, s_cancel, s_ended, s_b) = _three(env)
    assert {r["id"] for r in om.get(f"{SESSIONS}?course_id={b['id']}").json()} == {s_b}
    assert {r["id"] for r in om.get(f"{SESSIONS}?course_id={a['id']}").json()} == {s_open, s_cancel, s_ended}
    d3 = (datetime.now(TAIPEI) + timedelta(days=3)).date().isoformat()
    got = om.get(f"{SESSIONS}?from={d3}&to={d3}").json()
    assert {r["id"] for r in got} >= {s_open, s_b} and s_ended not in {r["id"] for r in got}
    assert om.get(f"{SESSIONS}?from=2000-01-01&to=2000-01-02").json() == []


def test_清單_已停課且已過去的場次只算停課_不算已結束(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    past = "date_trunc('hour', now()) - interval '3 days'"
    sid = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], past, status="cancelled")
    assert [r["id"] for r in om.get(f"{SESSIONS}?status=cancelled").json()] == [sid]
    assert om.get(f"{SESSIONS}?status=ended").json() == []
    assert om.get(f"{SESSIONS}?status=open").json() == []


@pytest.mark.parametrize("query", ["course_id=0", f"course_id={2**63}", "course_id=abc", "status=x", "from=abc", "to=2026-13-01"])
def test_清單_參數越界或格式錯_400(env, query):
    app, _, ids = env
    om = client(app, "ops_manager")
    make(om, ids)
    res = om.get(f"{SESSIONS}?{query}")
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("who", ["front_desk", "coach", "sys_admin", "member"])
def test_無權者403_訪客401_不回資料(env, who):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    sid = post(om, a["id"], slot("10:00", "11:00")).json()["id"]
    c = client(app, who)
    calls = (
        c.get(SESSIONS),
        c.get(f"{SESSIONS}?course_id=0"),  # 403 先於參數驗證
        post(c, a["id"], slot("12:00", "13:00")),
        c.post(f"{SESSIONS}/{sid}/cancel"),
        c.post(f"{SESSIONS}/abc/cancel"),
    )
    if who == "member":  # Story 8.3：會員可讀 GET /sessions（會員分支），其餘端點仍 403
        assert calls[0].status_code == 200 and calls[1].status_code == 400  # 參數格式仍驗證
        calls = calls[2:]
    for res in calls:
        assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN" and "瑜珈入門" not in res.text
    g = client(app, "guest")
    for res in (g.get(SESSIONS), post(g, a["id"], slot("12:00", "13:00")), g.post(f"{SESSIONS}/{sid}/cancel")):
        assert res.status_code == 401
    assert count(engine) == 1 and session_row(engine, sid)[2] == "open"
