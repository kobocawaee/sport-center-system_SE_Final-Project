"""Story 8.3：瀏覽與報名課程（EnrollmentSource 經 POST /payments）、GET /sessions 兩分支、停課連動報名與退款。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.modules.courses import repository as course_repo
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from tests.integration.test_courses import PW, add_session, client, env, make  # noqa: F401

pytestmark = pytest.mark.integration
PAY = "/api/v1/payments"
SESSIONS = "/api/v1/sessions"
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
START = "'2026-11-08 10:00+08'::timestamptz"  # 場次開始（NOW 之後 3 天）


def pay(c, sid, outcome="success", key="K1"):
    return c.post(PAY, json={"source_type": "enrollment", "target": sid, "outcome": outcome}, headers={"Idempotency-Key": key})


def rows(engine, sql, **params):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(sql), params).mappings()]


def add_member(engine, email, category="general"):
    with engine.begin() as c:
        return c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) "
                 "VALUES (:e,'2000-01-02','0922222222',:e,:h,:c) RETURNING id"),
            {"e": email, "h": hash_password(PW), "c": category},
        ).scalar_one()


def login(app, email):
    c = client(app, "guest")
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def seed_enrollment(engine, member_id, session_id, status, amount=400):
    with engine.begin() as c:
        return c.execute(
            text("INSERT INTO enrollment(member_id,session_id,status,enrolled_at,amount_payable) VALUES (:m,:s,:st,now(),:a) RETURNING id"),
            {"m": member_id, "s": session_id, "st": status, "a": amount},
        ).scalar_one()


def setup(env, start=START, **course):
    app, engine, ids = env
    app.state.clock = FixedClock(NOW)
    c = make(client(app, "ops_manager"), ids, **course)
    sid = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], start)
    return app, engine, ids, c, sid, client(app, "member")


def test_報名成功_enrolled_金額400_付款一列(env):
    app, engine, _, _, sid, m = setup(env)
    res = pay(m, sid)
    assert res.status_code == 200, res.text
    assert res.json()["result"] == "paid" and res.json()["amount"] == 400 and res.json()["item_name"] == "瑜珈入門"
    (e,) = rows(engine, "SELECT * FROM enrollment")
    assert (e["session_id"], e["status"], e["amount_payable"]) == (sid, "enrolled", 400)
    (p,) = rows(engine, "SELECT * FROM payment")
    assert (p["amount"], p["source_type"], p["source_id"], p["type"]) == (400, "enrollment", e["id"], "payment")


@pytest.mark.rule("R11")
def test_長者實付200(env):
    app, engine, _, _, sid, _ = setup(env)
    add_member(engine, "old@x.com", "senior")
    res = pay(login(app, "old@x.com"), sid)
    assert res.status_code == 200 and res.json()["amount"] == 200
    assert rows(engine, "SELECT amount_payable FROM enrollment")[0]["amount_payable"] == 200


@pytest.mark.parametrize(
    "category,expected",
    [("general", 400), ("senior", 200), ("disabled", 200), ("local_resident", 320)],
    ids=["一般", "長者", "身障", "在地居民"],
)
@pytest.mark.rule("R11")
def test_四種身分別_報名實付(env, category, expected):
    # Story 10.4：R11 身分別折扣適用於報名（課程價格 400）
    app, engine, _, _, sid, _ = setup(env)
    add_member(engine, "cat@x.com", category)
    res = pay(login(app, "cat@x.com"), sid)
    assert res.status_code == 200 and res.json()["amount"] == expected, res.text
    assert rows(engine, "SELECT amount_payable FROM enrollment")[0]["amount_payable"] == expected


def test_付款失敗_無報名無付款(env):
    _, engine, _, _, sid, m = setup(env)
    res = pay(m, sid, "failure")
    assert res.status_code == 200 and res.json()["result"] == "failed"
    assert rows(engine, "SELECT * FROM enrollment") == [] and rows(engine, "SELECT * FROM payment") == []


@pytest.mark.rule("R7")
def test_停權中報名_422_不扣款(env):
    _, engine, _, _, sid, m = setup(env)
    with engine.begin() as c:
        mem = c.execute(text("SELECT id FROM member WHERE email='m@x.com'")).scalar_one()
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": mem, "n": NOW},
        )
    res = pay(m, sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SUSPENDED"
    assert res.json()["error"]["details"]["end_date"] == "2026-11-30"
    assert rows(engine, "SELECT * FROM enrollment") == [] and rows(engine, "SELECT * FROM payment") == []


@pytest.mark.parametrize("status", ["enrolled", "waitlisted", "pending_payment", "attended", "absent"])
def test_已有有效報名再報名_409(env, status):
    _, engine, _, _, sid, m = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed_enrollment(engine, mem, sid, status)
    res = pay(m, sid, key="K2")
    assert res.status_code == 409 and res.json()["error"]["code"] == "ALREADY_ENROLLED"
    assert rows(engine, "SELECT * FROM payment") == []


def test_取消報名後可再報名_不被誤擋(env):
    _, engine, _, _, sid, m = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed_enrollment(engine, mem, sid, "cancelled")
    assert pay(m, sid, key="K2").status_code == 200
    assert sorted(r["status"] for r in rows(engine, "SELECT status FROM enrollment")) == ["cancelled", "enrolled"]


@pytest.mark.parametrize("status", ["attended", "absent"])
def test_唯一索引納入已點名狀態_同會員同場次不能有兩筆(env, status):
    """Story 8.8 修正：點名後（attended／absent）仍是有效報名，資料庫最終防線要擋下重複。"""
    from sqlalchemy.exc import IntegrityError

    _, engine, _, _, sid, _ = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed_enrollment(engine, mem, sid, status)
    with pytest.raises(IntegrityError, match="uq_enrollment_active"):
        seed_enrollment(engine, mem, sid, "enrolled")


def test_取消後可再報名(env):
    _, engine, _, _, sid, m = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed_enrollment(engine, mem, sid, "cancelled")
    assert pay(m, sid).status_code == 200


def test_partial_unique_為最終防線(env):
    _, engine, _, _, sid, _ = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed_enrollment(engine, mem, sid, "waitlisted")
    with pytest.raises(Exception, match="uq_enrollment_active"):
        seed_enrollment(engine, mem, sid, "enrolled")


def test_課程下架_422_COURSE_INACTIVE(env):
    app, engine, ids, c, sid, m = setup(env)
    assert client(app, "ops_manager").patch(f"/api/v1/courses/{c['id']}", json={"status": "inactive"}).status_code == 200
    res = pay(m, sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "COURSE_INACTIVE"
    assert rows(engine, "SELECT * FROM payment") == []


def test_場次停課_422_SESSION_NOT_OPEN(env):
    app, engine, _, _, sid, m = setup(env)
    with engine.begin() as c:
        c.execute(text("UPDATE course_session SET status='cancelled'"))
    res = pay(m, sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_NOT_OPEN"


@pytest.mark.parametrize("delta", [timedelta(0), timedelta(minutes=30)])
def test_場次已開始_422_SESSION_STARTED_剛好開始也算(env, delta):
    app, engine, _, _, sid, _ = setup(env)
    app.state.clock = FixedClock(datetime(2026, 11, 8, 10, 0, tzinfo=TZ) + delta)
    res = pay(client(app, "member"), sid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_STARTED"
    assert rows(engine, "SELECT * FROM payment") == []


def test_場次不存在_404(env):
    *_, m = setup(env)
    assert pay(m, 999999).status_code == 404


def test_額滿_409_SESSION_FULL_整筆回滾(env):
    app, engine, _, _, sid, m = setup(env)
    a, b = add_member(engine, "a@x.com"), add_member(engine, "b@x.com")
    seed_enrollment(engine, a, sid, "enrolled")
    seed_enrollment(engine, b, sid, "enrolled")
    res = pay(m, sid)
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_FULL"
    assert rows(engine, "SELECT * FROM payment") == []
    assert len(rows(engine, "SELECT * FROM enrollment")) == 2


def test_名額計算_待繳費占名額_已取消不占_出缺席都占(env):
    app, engine, _, _, sid, m = setup(env)
    a, b, c = (add_member(engine, f"{n}@x.com") for n in "abc")
    seed_enrollment(engine, a, sid, "pending_payment")
    seed_enrollment(engine, b, sid, "attended")
    seed_enrollment(engine, c, sid, "cancelled")
    assert pay(m, sid).json()["error"]["code"] == "SESSION_FULL"
    with engine.begin() as conn:
        conn.execute(text("UPDATE enrollment SET status='absent' WHERE status='attended'"))
    assert pay(m, sid).json()["error"]["code"] == "SESSION_FULL"
    with engine.begin() as conn:
        conn.execute(text("UPDATE enrollment SET status='cancelled' WHERE status='pending_payment'"))
    assert pay(m, sid).status_code == 200  # 只剩 1 位 absent 占用，尚有 1 名額


def test_同key重送_只一筆報名一筆付款_回第一次結果(env):
    _, engine, _, _, sid, m = setup(env)
    first = pay(m, sid)
    second = pay(m, sid)
    assert second.status_code == 200 and second.json()["payment_id"] == first.json()["payment_id"]
    assert len(rows(engine, "SELECT * FROM enrollment")) == 1 and len(rows(engine, "SELECT * FROM payment")) == 1


def test_同key並行重送_後到者prepare遇ALREADY_ENROLLED_仍回放第一次結果(env, monkeypatch):
    """模擬競態：後到者第一次重查時尚看不到對方的付款列，在 prepare 才遇到 ALREADY_ENROLLED，須改回放而非 409。"""
    from app.modules.payments import service as pay_service

    _, engine, _, _, sid, m = setup(env)
    first = pay(m, sid)
    real, calls = pay_service._find_replay, []

    def blind_first(*args, **kwargs):
        calls.append(1)
        return None if len(calls) == 1 else real(*args, **kwargs)

    monkeypatch.setattr(pay_service, "_find_replay", blind_first)
    second = pay(m, sid)
    assert second.status_code == 200 and second.json()["payment_id"] == first.json()["payment_id"]
    assert len(rows(engine, "SELECT * FROM enrollment")) == 1 and len(rows(engine, "SELECT * FROM payment")) == 1


def test_同key不同場次_IDEMPOTENCY_KEY_REUSED(env):
    app, engine, ids, c, sid, m = setup(env)
    sid2 = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], "'2026-11-09 10:00+08'::timestamptz")
    assert pay(m, sid).status_code == 200
    res = pay(m, sid2)
    assert res.status_code == 409 and res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize("who,status", [("front_desk", 403), ("coach", 403), ("ops_manager", 403), ("guest", 401)])
def test_員工與訪客報名被擋(env, who, status):
    app, engine, *_ , sid, _ = setup(env)
    res = pay(client(app, who), sid)
    assert res.status_code == status
    assert rows(engine, "SELECT * FROM enrollment") == []


def test_預覽金額與付款一致_額滿時預覽也回SESSION_FULL(env):
    app, engine, _, _, sid, m = setup(env)
    res = m.get(f"{PAY}/preview", params={"source_type": "enrollment", "target": sid})
    assert res.status_code == 200 and res.json()["amount"] == 400
    a, b = add_member(engine, "a@x.com"), add_member(engine, "b@x.com")
    seed_enrollment(engine, a, sid, "enrolled")
    seed_enrollment(engine, b, sid, "enrolled")
    res = m.get(f"{PAY}/preview", params={"source_type": "enrollment", "target": sid})
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_FULL"


# ---- GET /sessions ----


def test_會員場次清單_只列可報名_含剩餘名額與實付金額(env):
    app, engine, ids, c, sid, m = setup(env)
    other = make(client(app, "ops_manager"), ids, name="下架課", classroom_id=ids["小教室"])
    add_session(engine, other["id"], ids["c02"], ids["小教室"], START)
    client(app, "ops_manager").patch(f"/api/v1/courses/{other['id']}", json={"status": "inactive"})
    add_session(engine, c["id"], ids["c01"], ids["韻律教室"], "'2026-11-09 10:00+08'::timestamptz", status="cancelled")
    add_session(engine, c["id"], ids["c01"], ids["韻律教室"], "'2026-11-01 10:00+08'::timestamptz")  # 已過去
    a = add_member(engine, "a@x.com")
    seed_enrollment(engine, a, sid, "pending_payment")
    seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "cancelled")
    res = m.get(SESSIONS, params={"status": "cancelled", "course_id": 999})  # 會員的參數無效
    assert res.status_code == 200
    (s,) = res.json()
    assert (s["id"], s["remaining_seats"], s["amount_payable"], s["course_name"], s["coach_name"]) == (sid, 1, 400, "瑜珈入門", "教練一")
    assert s["classroom_name"] == "韻律教室" and s["enrolled_count"] is None and s["refundable_total"] is None


@pytest.mark.rule("R11")
def test_會員場次清單_長者金額折扣(env):
    app, engine, *_ = setup(env)
    add_member(engine, "old@x.com", "senior")
    (s,) = login(app, "old@x.com").get(SESSIONS).json()
    assert s["amount_payable"] == 200


def test_管理分支_全部場次附人數與可退總額(env):
    app, engine, ids, c, sid, _ = setup(env)
    a, b, d = (add_member(engine, f"{n}@x.com") for n in "abd")
    seed_enrollment(engine, a, sid, "enrolled", 400)
    seed_enrollment(engine, b, sid, "waitlisted", None)
    seed_enrollment(engine, d, sid, "pending_payment", 400)
    past = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], "'2026-11-01 10:00+08'::timestamptz")
    res = client(app, "ops_manager").get(SESSIONS)
    assert res.status_code == 200
    by_id = {s["id"]: s for s in res.json()}
    s = by_id[sid]
    assert (s["enrolled_count"], s["waitlist_count"], s["pending_count"], s["refundable_total"]) == (1, 1, 1, 400)
    assert by_id[past]["enrolled_count"] == 0 and s["remaining_seats"] is None and s["amount_payable"] is None


@pytest.mark.parametrize("who,status", [("front_desk", 403), ("coach", 403), ("sys_admin", 403), ("guest", 401)])
def test_場次清單_其他角色_403_訪客_401(env, who, status):
    app, *_ = setup(env)
    assert client(app, who).get(SESSIONS).status_code == status
    assert client(app, who).get(SESSIONS, params={"course_id": 0}).status_code == status  # 403 先於參數驗證


# ---- 停課連動 ----


def seed_payment(engine, enrollment_id, amount=400):
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                 "SELECT member_id,'enrollment',id,:a,'payment','online_sim',:k,now() FROM enrollment WHERE id=:i"),
            {"k": f"seed-{enrollment_id}", "i": enrollment_id, "a": amount},
        )


def seed_four(engine, sid):
    a, b, c, d = (add_member(engine, f"{n}@x.com") for n in "abcd")
    ids_ = {}
    for key, mem, st, amt in (("a", a, "enrolled", 400), ("b", b, "enrolled", 400), ("c", c, "waitlisted", None), ("d", d, "pending_payment", 400)):
        ids_[key] = seed_enrollment(engine, mem, sid, st, amt)
    with engine.begin() as conn:  # 已報名者要有付款列才能退款
        for key in ("a", "b"):
            conn.execute(
                text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                     "SELECT member_id,'enrollment',id,400,'payment','online_sim',:k,now() FROM enrollment WHERE id=:i"),
                {"k": f"seed-{key}", "i": ids_[key]},
            )
    return ids_, (a, b, c, d)


def test_停課_四筆報名取消_已報名者各退400_四則通知(env):
    app, engine, _, _, sid, _ = setup(env)
    e, members = seed_four(engine, sid)
    res = client(app, "ops_manager").post(f"{SESSIONS}/{sid}/cancel")
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert {r["status"] for r in rows(engine, "SELECT status FROM enrollment")} == {"cancelled"}
    refunds = rows(engine, "SELECT source_type, source_id, amount, member_id FROM payment WHERE type='refund' ORDER BY source_id")
    assert [(r["source_type"], r["source_id"], r["amount"], r["member_id"]) for r in refunds] == [
        ("enrollment", e["a"], 400, members[0]),
        ("enrollment", e["b"], 400, members[1]),
    ]  # 退給各自報名的會員
    notes = rows(engine, "SELECT member_id, event_type, content FROM notification WHERE event_type='session_cancelled'")
    assert sorted(n["member_id"] for n in notes) == sorted(members)
    assert all("瑜珈入門" in n["content"] for n in notes)  # 通知內文帶課程名


def test_停課失敗_整筆回滾_場次報名維持_無退款列(env, monkeypatch):
    app, engine, _, _, sid, _ = setup(env)
    seed_four(engine, sid)
    from app.modules.courses import service

    real, calls = service.payments.refund, []

    def flaky(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(*args, **kwargs)

    monkeypatch.setattr(service.payments, "refund", flaky)
    c = client(app, "ops_manager")
    c.raise_server_exceptions = False
    res = c.post(f"{SESSIONS}/{sid}/cancel")
    assert res.status_code == 500
    assert rows(engine, "SELECT status FROM course_session")[0]["status"] == "open"
    assert sorted(r["status"] for r in rows(engine, "SELECT status FROM enrollment")) == ["enrolled", "enrolled", "pending_payment", "waitlisted"]
    assert rows(engine, "SELECT * FROM payment WHERE type='refund'") == []
    assert rows(engine, "SELECT * FROM notification WHERE event_type='session_cancelled'") == []


def test_已開始場次不可停課_422_SESSION_STARTED(env):
    app, engine, _, _, sid, _ = setup(env)
    app.state.clock = FixedClock(datetime(2026, 11, 8, 10, 0, tzinfo=TZ))
    res = client(app, "ops_manager").post(f"{SESSIONS}/{sid}/cancel")  # 快轉後才登入
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_STARTED"
    assert rows(engine, "SELECT status FROM course_session")[0]["status"] == "open"


def test_已停課再停課_409_優先於已開始(env):
    app, engine, _, _, sid, _ = setup(env)
    om = client(app, "ops_manager")
    assert om.post(f"{SESSIONS}/{sid}/cancel").status_code == 200
    app.state.clock = FixedClock(datetime(2026, 11, 9, 10, 0, tzinfo=TZ))
    om = client(app, "ops_manager")
    assert om.post(f"{SESSIONS}/{sid}/cancel").json()["error"]["code"] == "SESSION_ALREADY_CANCELLED"


def test_停課過程中有新會員報名_409_SESSION_ENROLLMENT_CHANGED(env, monkeypatch):
    """第一次無鎖讀取時還沒有的會員，鎖住場次後重讀才出現 → 整筆拒絕，場次與報名不變。"""
    app, engine, _, _, sid, _ = setup(env)
    late = add_member(engine, "late@x.com")
    real, calls = course_repo.list_active_enrollments, []

    def racing(session, session_id, *, for_update=False):
        calls.append(1)
        if len(calls) == 1:
            return []  # 模擬第 ① 步時尚無人報名
        return real(session, session_id, for_update=for_update)

    e = seed_enrollment(engine, late, sid, "enrolled")
    seed_payment(engine, e)
    monkeypatch.setattr(course_repo, "list_active_enrollments", racing)
    res = client(app, "ops_manager").post(f"{SESSIONS}/{sid}/cancel")
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_ENROLLMENT_CHANGED"
    assert res.json()["error"]["details"]["enrolled_count"] == 1
    assert rows(engine, "SELECT status FROM course_session")[0]["status"] == "open"
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "enrolled"
    monkeypatch.setattr(course_repo, "list_active_enrollments", real)
    assert client(app, "ops_manager").post(f"{SESSIONS}/{sid}/cancel").status_code == 200  # 重試成功


def test_停課_已報名但金額為0不退款也不報錯(env):
    app, engine, _, _, sid, _ = setup(env)
    seed_enrollment(engine, add_member(engine, "z@x.com"), sid, "enrolled", 0)
    assert client(app, "ops_manager").post(f"{SESSIONS}/{sid}/cancel").status_code == 200
    assert rows(engine, "SELECT * FROM payment WHERE type='refund'") == []
