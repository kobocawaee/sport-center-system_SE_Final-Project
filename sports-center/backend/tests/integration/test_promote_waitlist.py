"""Story 8.6：候補自動遞補、待繳費付款（enrollment_id）、逾期 job、補掃 job、空位保留給候補。"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.courses import repository as course_repo
from app.modules.courses.jobs import EXPIRE_PENDING_JOB
from app.modules.courses.service import lock_waitlist_members, promote_waitlist
from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from app.platform.scheduler import run_due_jobs
from app.platform.uow import open_uow
from tests.integration.test_courses import add_session, client, env  # noqa: F401
from tests.integration.test_enrollment import (  # noqa: F401
    NOW, PAY, SESSIONS, TZ, add_member, login, rows, setup,
)

pytestmark = pytest.mark.integration
ENROLL = "/api/v1/enrollments"
START_AT = datetime(2026, 11, 8, 10, 0, tzinfo=TZ)  # setup 預設場次開始；名額 2


def seed(engine, member_id, sid, status, minutes=0, amount=None, deadline=None):
    """寫入報名；`minutes` 決定 enrolled_at（候補順位依此排序）。"""
    with engine.begin() as c:
        return c.execute(
            text("INSERT INTO enrollment(member_id,session_id,status,enrolled_at,amount_payable,payment_deadline) "
                 "VALUES (:m,:s,:st,:t,:a,:d) RETURNING id"),
            {"m": member_id, "s": sid, "st": status, "t": NOW - timedelta(days=1) + timedelta(minutes=minutes),
             "a": amount, "d": deadline},
        ).scalar_one()


def fill(engine, sid, n=2, prefix="f"):
    """坐滿 n 個 enrolled（各有一筆 400 的付款，取消時可退款）。"""
    ids = []
    for i in range(n):
        mem = add_member(engine, f"{prefix}{i}@x.com")
        eid = seed(engine, mem, sid, "enrolled", i, 400)
        with engine.begin() as c:
            c.execute(
                text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                     "VALUES (:m,'enrollment',:i,400,'payment','online_sim',:k,now())"),
                {"m": mem, "i": eid, "k": f"seed-{eid}"},
            )
        ids.append(eid)
    return ids


def waiters(engine, sid, names):
    """依序加入候補，回傳 [(member_id, enrollment_id)]。"""
    out = []
    for i, name in enumerate(names):
        mem = add_member(engine, f"{name}@x.com")
        out.append((mem, seed(engine, mem, sid, "waitlisted", 100 + i)))
    return out


def st(engine, eid):
    return rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=eid)[0]["status"]


def enr(engine, eid):
    return rows(engine, "SELECT * FROM enrollment WHERE id=:i", i=eid)[0]


def notes(engine, event):
    return rows(engine, "SELECT member_id, content FROM notification WHERE event_type=:e ORDER BY id", e=event)


def cancel(c, eid):
    return c.post(f"{ENROLL}/{eid}/cancel")


def pay_eid(c, eid, outcome="success", key="K1"):
    return c.post(PAY, json={"source_type": "enrollment", "enrollment_id": eid, "outcome": outcome}, headers={"Idempotency-Key": key})


def at_clock(app, when):
    app.state.clock = FixedClock(when)


def job(result, name):
    return next(j for j in result.jobs if j.name == name)


# ---- 取消後遞補 ----


@pytest.mark.rule("R5")
def test_取消enrolled後遞補第1位_期限與通知_第2位順位前移(env):
    app, engine, *_, sid, m = setup(env)
    register_notifier(NotificationService())
    (x, _) = fill(engine, sid)
    (a, ea), (b, eb) = waiters(engine, sid, ["a", "b"])
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    with engine.begin() as c:  # 讓 m 成為被取消者
        c.execute(text("UPDATE enrollment SET member_id=:m WHERE id=:i"), {"m": mem, "i": x})
    res = cancel(m, x)
    assert res.status_code == 200, res.text
    e = enr(engine, ea)
    assert (e["status"], e["amount_payable"]) == ("pending_payment", 400)
    assert e["payment_deadline"] == NOW + timedelta(hours=24)
    assert st(engine, eb) == "waitlisted"
    assert [n["member_id"] for n in notes(engine, "waitlist_promoted")] == [a]
    assert login(app, "b@x.com").get(SESSIONS).json()[0]["my_waitlist_position"] == 1


@pytest.mark.rule("R5")
def test_取消pending_payment也遞補_取消waitlisted不遞補(env):
    app, engine, *_, sid, m = setup(env)
    register_notifier(NotificationService())
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    seed(engine, add_member(engine, "f@x.com"), sid, "enrolled", 0, 400)
    pend = seed(engine, mem, sid, "pending_payment", 1, 400, NOW + timedelta(hours=5))
    ((a, ea),) = waiters(engine, sid, ["a"])
    assert cancel(m, pend).status_code == 200
    assert st(engine, ea) == "pending_payment"
    # 取消候補者本人：不觸發遞補（沒有空位也沒有人可遞補，名額狀態不變）
    ((b, eb), (c2, ec)) = waiters(engine, sid, ["b", "c"])
    assert cancel(login(app, "b@x.com"), eb).status_code == 200
    assert st(engine, ec) == "waitlisted"


@pytest.mark.rule("R5")
def test_有空位時取消waitlisted_不觸發遞補(env):
    """審查補強：場次有 1 個空位、2 位候補（直接寫入的狀態），取消候補者 b 不得遞補 a 或 c。"""
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    seed(engine, add_member(engine, "f@x.com"), sid, "enrolled", 0, 400)
    ((a, ea), (b, eb), (c2, ec)) = waiters(engine, sid, ["a", "b", "c"])
    assert cancel(login(app, "b@x.com"), eb).status_code == 200
    assert st(engine, ea) == "waitlisted"
    assert st(engine, ec) == "waitlisted"
    assert len(notes(engine, "waitlist_promoted")) == 0


@pytest.mark.parametrize(
    "delta,promoted", [(timedelta(hours=2, minutes=1), True), (timedelta(hours=2), False), (timedelta(hours=1), False)]
)
@pytest.mark.rule("R5")
def test_遞補邊界_2h01m遞補_剛好2h不遞補(env, delta, promoted):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    xs = fill(engine, sid)
    ((a, ea),) = waiters(engine, sid, ["a"])
    at_clock(app, START_AT - delta)
    xc = login(app, "f0@x.com")
    assert cancel(xc, xs[0]).status_code == 200
    assert st(engine, ea) == ("pending_payment" if promoted else "waitlisted")
    assert len(notes(engine, "waitlist_promoted")) == (1 if promoted else 0)


@pytest.mark.rule("R5")
def test_期限不晚於場次開始_距開始20小時_deadline為開始時間(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    xs = fill(engine, sid)
    ((a, ea),) = waiters(engine, sid, ["a"])
    at_clock(app, START_AT - timedelta(hours=20))
    assert cancel(login(app, "f0@x.com"), xs[0]).status_code == 200
    assert enr(engine, ea)["payment_deadline"] == START_AT


@pytest.mark.rule("R5")
def test_期限為now加繳費小時_參數可調(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    xs = fill(engine, sid)
    ((a, ea),) = waiters(engine, sid, ["a"])
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='6' WHERE param_key='payment_deadline_hours'"))
    try:
        assert cancel(login(app, "f0@x.com"), xs[0]).status_code == 200
        assert enr(engine, ea)["payment_deadline"] == NOW + timedelta(hours=6)
    finally:
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='24' WHERE param_key='payment_deadline_hours'"))


@pytest.mark.rule("R11")
def test_遞補金額依遞補當下身分別折扣(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    xs = fill(engine, sid)
    senior = add_member(engine, "old@x.com", "senior")
    ea = seed(engine, senior, sid, "waitlisted", 100)
    assert cancel(login(app, "f0@x.com"), xs[0]).status_code == 200
    assert enr(engine, ea)["amount_payable"] == 200


def _suspend(engine, mem):
    with engine.begin() as c:
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": mem, "n": NOW},
        )


@pytest.mark.rule("R5")
def test_停權者輪到_cancelled不記點不通知_下一位遞補(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    xs = fill(engine, sid)
    (a, ea), (b, eb) = waiters(engine, sid, ["a", "b"])
    _suspend(engine, a)
    violations = len(rows(engine, "SELECT * FROM violation"))
    assert cancel(login(app, "f0@x.com"), xs[0]).status_code == 200
    assert st(engine, ea) == "cancelled" and st(engine, eb) == "pending_payment"
    assert [n["member_id"] for n in notes(engine, "waitlist_promoted")] == [b]
    assert len(rows(engine, "SELECT * FROM violation")) == violations


@pytest.mark.rule("R5")
def test_兩空位三候補_順位1_2遞補_3仍候補_不重複遞補(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    (a, ea), (b, eb), (c3, ec) = waiters(engine, sid, ["a", "b", "c"])
    with open_uow(engine, FixedClock(NOW)) as uow:
        locked = lock_waitlist_members(uow, sid)
        course_repo.get_session_for_enroll(uow.session, sid, for_update=True)
        assert promote_waitlist(uow, sid, locked) == 2
        assert promote_waitlist(uow, sid, locked) == 0  # 再呼叫不會多遞補
    assert [st(engine, e) for e in (ea, eb, ec)] == ["pending_payment", "pending_payment", "waitlisted"]
    assert len(notes(engine, "waitlist_promoted")) == 2


def test_promote_遇到未鎖的候補者即停止(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    (a, ea), (b, eb) = waiters(engine, sid, ["a", "b"])
    with open_uow(engine, FixedClock(NOW)) as uow:
        course_repo.get_session_for_enroll(uow.session, sid, for_update=True)
        assert promote_waitlist(uow, sid, {b}) == 0  # 第 1 位 a 未鎖：停止，不跳過
    assert st(engine, ea) == "waitlisted" and st(engine, eb) == "waitlisted"


@pytest.mark.rule("R5")
def test_場次已停課或已開始_不遞補(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    ((a, ea),) = waiters(engine, sid, ["a"])
    with engine.begin() as c:
        c.execute(text("UPDATE course_session SET status='cancelled' WHERE id=:i"), {"i": sid})
    with open_uow(engine, FixedClock(NOW)) as uow:
        assert promote_waitlist(uow, sid, {a}) == 0


# ---- 以 enrollment_id 付款 ----


def _pending(app, engine, sid, email="m@x.com", deadline=None, amount=400):
    mem = rows(engine, "SELECT id FROM member WHERE email=:e", e=email)[0]["id"]
    return seed(engine, mem, sid, "pending_payment", 0, amount, deadline or NOW + timedelta(hours=24))


def test_期限內以enrollment_id付款_enrolled_一筆payment_金額為amount_payable(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid, amount=350)
    res = pay_eid(m, eid)
    assert res.status_code == 200, res.text
    assert res.json()["result"] == "paid" and res.json()["amount"] == 350 and res.json()["item_name"] == "瑜珈入門"
    assert st(engine, eid) == "enrolled"
    (p,) = rows(engine, "SELECT * FROM payment")
    assert (p["amount"], p["source_type"], p["source_id"], p["type"]) == (350, "enrollment", eid, "payment")
    assert len(rows(engine, "SELECT * FROM enrollment")) == 1  # 原列改狀態，不另建


def test_enrollment_id預覽_金額與項目(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid, amount=350)
    res = m.get("/api/v1/payments/preview", params={"source_type": "enrollment", "enrollment_id": eid})
    assert res.status_code == 200 and res.json() == {"source_type": "enrollment", "item_name": "瑜珈入門", "amount": 350}


def test_付款失敗_報名維持待繳費(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid)
    res = pay_eid(m, eid, "failure")
    assert res.status_code == 200 and res.json()["result"] == "failed"
    assert st(engine, eid) == "pending_payment" and rows(engine, "SELECT * FROM payment") == []


def test_他人的報名_404_先於逾期檢查(env):
    app, engine, *_, sid, m = setup(env)
    add_member(engine, "o@x.com")
    eid = _pending(app, engine, sid, "o@x.com", deadline=NOW - timedelta(hours=1))
    res = pay_eid(m, eid)
    assert res.status_code == 404
    assert m.get("/api/v1/payments/preview", params={"source_type": "enrollment", "enrollment_id": eid}).status_code == 404


def test_不存在的enrollment_id_404(env):
    _, _, *_, m = setup(env)
    assert pay_eid(m, 999999).status_code == 404


@pytest.mark.parametrize("delta,ok", [(timedelta(seconds=-1), True), (timedelta(0), False), (timedelta(seconds=1), False)])
@pytest.mark.rule("R5")
def test_期限邊界_剛好等於期限即逾期(env, delta, ok):
    app, engine, *_, sid, _ = setup(env)
    deadline = NOW + timedelta(hours=3)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    eid = seed(engine, mem, sid, "pending_payment", 0, 400, deadline)
    at_clock(app, deadline + delta)
    res = pay_eid(login(app, "m@x.com"), eid)
    if ok:
        assert res.status_code == 200 and st(engine, eid) == "enrolled"
    else:
        assert res.status_code == 422 and res.json()["error"]["code"] == "PAYMENT_DEADLINE_PASSED"
        assert st(engine, eid) == "pending_payment" and rows(engine, "SELECT * FROM payment") == []


@pytest.mark.parametrize("status", ["waitlisted", "cancelled", "attended", "absent"])
def test_非待繳費_422_ENROLLMENT_NOT_PAYABLE(env, status):
    app, engine, *_, sid, m = setup(env)
    mem = rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]
    eid = seed(engine, mem, sid, status, 0, 400)
    res = pay_eid(m, eid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "ENROLLMENT_NOT_PAYABLE"


def test_已enrolled_409_ALREADY_PAID_同key重送回放同一筆(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid)
    first = pay_eid(m, eid, key="same")
    assert first.status_code == 200
    again = pay_eid(m, eid, key="same")
    assert again.status_code == 200 and again.json()["payment_id"] == first.json()["payment_id"]
    other = pay_eid(m, eid, key="different")
    assert other.status_code == 409 and other.json()["error"]["code"] == "ALREADY_PAID"
    assert len(rows(engine, "SELECT * FROM payment")) == 1


def test_同key不同內容_409_IDEMPOTENCY_KEY_REUSED_且場次付款的hash格式不變(env):
    import hashlib

    from app.modules.payments.service import request_hash

    assert request_hash("enrollment", 7) == hashlib.sha256(b"enrollment:7").hexdigest()  # 沒帶 enrollment_id：格式不變
    assert request_hash("enrollment", {"enrollment_id": 7}) != request_hash("enrollment", 7)
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid)
    assert pay_eid(m, eid, key="K9").status_code == 200
    res = m.post(PAY, json={"source_type": "enrollment", "target": sid, "outcome": "success"}, headers={"Idempotency-Key": "K9"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_target與enrollment_id_二擇一(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid)
    both = m.post(PAY, json={"source_type": "enrollment", "target": sid, "enrollment_id": eid, "outcome": "success"},
                  headers={"Idempotency-Key": "K"})
    neither = m.post(PAY, json={"source_type": "enrollment", "outcome": "success"}, headers={"Idempotency-Key": "K"})
    wrong_type = m.post(PAY, json={"source_type": "reservation", "enrollment_id": eid, "outcome": "success"},
                        headers={"Idempotency-Key": "K"})
    assert [r.status_code for r in (both, neither, wrong_type)] == [400, 400, 400]
    assert m.get("/api/v1/payments/preview", params={"source_type": "enrollment"}).status_code == 400
    assert m.get("/api/v1/payments/preview", params={"source_type": "enrollment", "target": sid, "enrollment_id": eid}).status_code == 400
    assert st(engine, eid) == "pending_payment"


# ---- 逾期 job ----

EXPIRE = "expire_pending_enrollments"
SWEEP = "promote_waitlist_sweep"


@pytest.mark.rule("R5")
def test_job_逾期前1秒不動_期限當秒取消_通知_無記點_同交易遞補下一位(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    fill(engine, sid, 1)
    deadline = NOW + timedelta(hours=1)
    pend_mem = add_member(engine, "p@x.com")
    pend = seed(engine, pend_mem, sid, "pending_payment", 0, 400, deadline)
    (b, eb) = waiters(engine, sid, ["b"])[0]
    r = job(run_due_jobs(deadline - timedelta(seconds=1), engine), EXPIRE)
    assert (r.processed, r.failed) == (0, 0) and st(engine, pend) == "pending_payment"
    r = job(run_due_jobs(deadline, engine), EXPIRE)
    assert (r.processed, r.failed) == (1, 0)
    assert st(engine, pend) == "cancelled" and st(engine, eb) == "pending_payment"
    assert [n["member_id"] for n in notes(engine, "promotion_expired")] == [pend_mem]
    assert [n["member_id"] for n in notes(engine, "waitlist_promoted")] == [b]
    assert enr(engine, eb)["payment_deadline"] == deadline + timedelta(hours=24)
    assert rows(engine, "SELECT * FROM violation") == []
    assert len(rows(engine, "SELECT * FROM payment")) == 1  # 只有 fill 的那筆；逾期取消不退款也不新增


@pytest.mark.rule("R5")
def test_job_逾期時距開始不足2小時_名額保持釋出_不遞補(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    fill(engine, sid, 1)
    deadline = START_AT - timedelta(hours=2)  # 期限＝距開始 2 小時整
    pend = seed(engine, add_member(engine, "p@x.com"), sid, "pending_payment", 0, 400, deadline)
    ((b, eb),) = waiters(engine, sid, ["b"])
    with Session(engine) as session, session.begin():  # 單獨跑逾期 handle（完整 tick 的候補截止 job 會先把 b 取消）
        EXPIRE_PENDING_JOB.handle(session, pend, deadline)
    assert st(engine, pend) == "cancelled" and st(engine, eb) == "waitlisted"
    assert notes(engine, "waitlist_promoted") == [] and len(notes(engine, "promotion_expired")) == 1


def test_job_冪等_再跑無副作用(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    fill(engine, sid, 1)
    deadline = NOW + timedelta(hours=1)
    seed(engine, add_member(engine, "p@x.com"), sid, "pending_payment", 0, 400, deadline)
    waiters(engine, sid, ["b"])
    assert job(run_due_jobs(deadline, engine), EXPIRE).processed == 1
    again = run_due_jobs(deadline, engine)
    assert (job(again, EXPIRE).processed, job(again, EXPIRE).failed) == (0, 0)
    assert (job(again, SWEEP).processed, job(again, SWEEP).failed) == (0, 0)
    assert len(notes(engine, "promotion_expired")) == 1 and len(notes(engine, "waitlist_promoted")) == 1


def test_job_期限內已付款者不被取消(env):
    app, engine, *_, sid, m = setup(env)
    eid = _pending(app, engine, sid, deadline=NOW + timedelta(hours=1))
    assert pay_eid(m, eid).status_code == 200
    r = job(run_due_jobs(NOW + timedelta(hours=2), engine), EXPIRE)
    assert r.processed == 0 and st(engine, eid) == "enrolled"


# ---- 空位保留給候補、補掃 job ----


def test_有保留名額時直接報名被擋_SESSION_FULL(env):
    app, engine, *_, sid, m = setup(env)
    seed(engine, add_member(engine, "f@x.com"), sid, "enrolled", 0, 400)  # 1 占用 + 1 候補 = 名額 2
    waiters(engine, sid, ["a"])
    res = m.post(PAY, json={"source_type": "enrollment", "target": sid, "outcome": "success"}, headers={"Idempotency-Key": "K"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_FULL"
    assert rows(engine, "SELECT * FROM payment") == []
    s = m.get(SESSIONS).json()[0]
    assert s["remaining_seats"] == 0 and s["waitlist_open"] is True
    other = m.post(f"{SESSIONS}/{sid}/waitlist")  # 加入候補照常可排隊
    assert other.status_code == 200 and other.json()["position"] == 2


def test_已過候補截止_保留名額失效_可直接報名(env):
    app, engine, *_, sid, _ = setup(env)
    seed(engine, add_member(engine, "f@x.com"), sid, "enrolled", 0, 400)
    waiters(engine, sid, ["a"])
    at_clock(app, START_AT - timedelta(hours=2))
    m = login(app, "m@x.com")
    s = m.get(SESSIONS).json()[0]
    assert s["remaining_seats"] == 1
    res = m.post(PAY, json={"source_type": "enrollment", "target": sid, "outcome": "success"}, headers={"Idempotency-Key": "K"})
    assert res.status_code == 200, res.text


def test_remaining_seats最低為0_不為負(env):
    app, engine, *_, sid, m = setup(env)
    fill(engine, sid)
    waiters(engine, sid, ["a", "b"])  # 占用 2 + 候補 2 > 名額 2
    assert m.get(SESSIONS).json()[0]["remaining_seats"] == 0
    with engine.begin() as c:  # 調低名額：占用已超過
        c.execute(text("UPDATE course SET seat_limit=1"))
    assert m.get(SESSIONS).json()[0]["remaining_seats"] == 0


def test_調高seat_limit_補掃job遞補候補_冪等(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    fill(engine, sid)
    (a, ea), (b, eb) = waiters(engine, sid, ["a", "b"])
    assert job(run_due_jobs(NOW, engine), SWEEP).processed == 0  # 額滿：不動
    with engine.begin() as c:
        c.execute(text("UPDATE course SET seat_limit=3"))
    r = job(run_due_jobs(NOW, engine), SWEEP)
    assert (r.processed, r.failed) == (1, 0)
    assert st(engine, ea) == "pending_payment" and st(engine, eb) == "waitlisted"
    again = job(run_due_jobs(NOW, engine), SWEEP)
    assert again.processed == 0 and len(notes(engine, "waitlist_promoted")) == 1


def test_補掃_已過候補截止不遞補(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    ((a, ea),) = waiters(engine, sid, ["a"])
    # 截止 job 在同一 tick 先執行，候補直接被取消；補掃不得遞補已過截止者
    run_due_jobs(START_AT - timedelta(hours=2), engine)
    assert st(engine, ea) == "cancelled" and notes(engine, "waitlist_promoted") == []


def test_job_已登記一次(env):
    from app.platform.scheduler import registry

    names = [j.name for j in registry.jobs()]
    assert names.count(EXPIRE) == 1 and names.count(SWEEP) == 1
