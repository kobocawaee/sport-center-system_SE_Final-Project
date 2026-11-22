"""Story 6.2：取消場地預約與退費、GET /payments/refund-preview、GET /counter/members/{member_no}/reservations、
GET /reservations/me 的 cancellable。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
PW = "Abc12345"
USE = "2026-11-07"  # 使用日（星期六）
BEFORE_DEADLINE = datetime(2026, 11, 6, 23, 59, 59, tzinfo=TZ)
AT_DEADLINE = datetime(2026, 11, 7, 0, 0, 0, tzinfo=TZ)


def at(day: str, hour: int) -> datetime:
    y, m, d = (int(x) for x in day.split("-"))
    return datetime(y, m, d, hour, tzinfo=TZ)


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(BEFORE_DEADLINE)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for name, role in (("fd", "front_desk"), ("coach", "coach"), ("ops", "ops_manager"), ("ad", "sys_admin")):
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:n,:r,'0900000000',:u,:h)"),
                {"n": name, "r": role, "u": role, "h": h},
            )
        for name, phone, email in (("甲", "0911111111", "a@x.com"), ("乙", "0922222222", "b@x.com"), ("丙", "0933333333", "c@x.com")):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                {"n": name, "p": phone, "e": email, "h": h},
            )
        c.execute(
            text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                 "VALUES ('羽球場A','羽球場','reservation',4,'06:00','22:00','open',now())")
        )
        for tt, price in (("weekday", 200), ("holiday", 200)):
            c.execute(
                text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                     "SELECT id,:tt,:p,'2026-01-01',now() FROM venue"),
                {"tt": tt, "p": price},
            )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def mid(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM member WHERE email=:e"), {"e": email}).scalar_one()


def member_no(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT member_no FROM member WHERE email=:e"), {"e": email}).scalar_one()


def client(app, who):
    c = TestClient(app)
    if who == "guest":
        return c
    path, body = (
        ("/api/v1/auth/member/login", {"email": who, "password": PW})
        if who.endswith("@x.com")
        else ("/api/v1/auth/staff/login", {"username": who, "password": PW})
    )
    assert c.post(path, json=body).status_code == 200
    return c


def seed(engine, email="a@x.com", day=USE, hour=14, status="confirmed", paid=True, amount=200, deadline=None, reason=None):
    """建立一筆預約；`paid` 且非待繳費時同時寫一筆付款列。回傳預約 id。"""
    start = at(day, hour)
    with engine.begin() as c:
        rid = c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,cancel_reason,created_at) "
                 "SELECT :m,id,:d,:s,:e,:st,:a,:dl,:r,now() FROM venue LIMIT 1 RETURNING id"),
            {"m": mid(engine, email), "d": day, "s": start, "e": start + timedelta(hours=1), "st": status, "a": amount,
             "dl": deadline or (start - timedelta(hours=1)), "r": reason},
        ).scalar_one()
        if paid and status not in ("pending_payment", "cancelled"):
            c.execute(
                text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                     "VALUES (:m,'reservation',:s,:a,'payment','online_sim',:k,now())"),
                {"m": mid(engine, email), "s": rid, "a": amount, "k": f"k{rid}"},
            )
    return rid


def row(engine, rid):
    with engine.connect() as c:
        return dict(c.execute(text("SELECT status, cancel_reason FROM reservation WHERE id=:i"), {"i": rid}).mappings().one())


def refunds(engine, rid):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(
            text("SELECT amount, staff_id, member_id, method, idempotency_key FROM payment WHERE source_type='reservation' AND source_id=:i AND type='refund'"),
            {"i": rid},
        ).mappings().all()]


def payments_count(engine, rid):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM payment WHERE source_type='reservation' AND source_id=:i"), {"i": rid}).scalar_one()


def code(res):
    return res.json()["error"]["code"]


def cancel(app, who, rid):
    return client(app, who).post(f"/api/v1/reservations/{rid}/cancel")


def set_now(app, now):
    app.state.clock = FixedClock(now)


# ---- AC1～AC8：取消 ----

@pytest.mark.rule("R6")
def test_使用日前一天結束前取消_全額退款_時段釋出(env):
    app, engine = env
    rid = seed(engine)
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 200, res.text
    assert res.json() == {"id": rid, "status": "cancelled", "cancel_reason": "member_cancelled", "refund_amount": 200}
    assert row(engine, rid) == {"status": "cancelled", "cancel_reason": "member_cancelled"}
    (r,) = refunds(engine, rid)
    assert r["amount"] == 200 and r["staff_id"] is None and r["idempotency_key"] is None and r["method"] == "online_sim"
    # AC8：釋出的時段立即可被他人預約
    body = {"venue_id": 1, "start_at": at(USE, 14).isoformat(), "hours": 1}
    with engine.connect() as c:
        body["venue_id"] = c.execute(text("SELECT id FROM venue")).scalar_one()
    assert client(app, "b@x.com").post("/api/v1/reservations", json=body).status_code == 201


@pytest.mark.rule("R6")
def test_使用日當天零點取消_成功但不退款(env):
    app, engine = env
    set_now(app, AT_DEADLINE)
    rid = seed(engine)
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 200 and res.json()["refund_amount"] == 0
    assert row(engine, rid)["status"] == "cancelled" and refunds(engine, rid) == []


@pytest.mark.parametrize("status", ["confirmed", "pending_payment"])
def test_已達開始時間_422_狀態不變(env, status):
    app, engine = env
    rid = seed(engine, status=status, deadline=at(USE, 20))
    set_now(app, at(USE, 14))  # 剛好等於開始時間
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 422 and code(res) == "CANCEL_AFTER_START"
    assert row(engine, rid)["status"] == status and refunds(engine, rid) == []
    set_now(app, at(USE, 14) + timedelta(minutes=30))
    assert code(cancel(app, "a@x.com", rid)) == "CANCEL_AFTER_START"


@pytest.mark.rule("R6")
def test_待繳費取消_無退款_無付款變動_時段立即釋出(env):
    app, engine = env
    rid = seed(engine, status="pending_payment", paid=False, deadline=at(USE, 13))
    before = payments_count(engine, rid)
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 200 and res.json()["refund_amount"] == 0
    assert row(engine, rid) == {"status": "cancelled", "cancel_reason": "member_cancelled"}
    assert payments_count(engine, rid) == before == 0
    with engine.connect() as c:
        vid = c.execute(text("SELECT id FROM venue")).scalar_one()
    assert client(app, "b@x.com").post(
        "/api/v1/reservations", json={"venue_id": vid, "start_at": at(USE, 14).isoformat(), "hours": 1}
    ).status_code == 201


@pytest.mark.parametrize("status", ["in_use", "completed", "no_show", "cancelled"])
def test_不可取消的狀態(env, status):
    app, engine = env
    rid = seed(engine, status=status, reason="member_cancelled" if status == "cancelled" else None)
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 422 and code(res) == "RESERVATION_NOT_CANCELLABLE"
    assert row(engine, rid)["status"] == status and refunds(engine, rid) == []


@pytest.mark.rule("R6")
def test_員工代取消_staff_cancelled_退款列記員工(env):
    app, engine = env
    rid = seed(engine)
    res = cancel(app, "front_desk", rid)
    assert res.status_code == 200 and res.json()["cancel_reason"] == "staff_cancelled" and res.json()["refund_amount"] == 200
    with engine.connect() as c:
        staff_id = c.execute(text("SELECT id FROM staff WHERE username='front_desk'")).scalar_one()
    (r,) = refunds(engine, rid)
    assert r["staff_id"] == staff_id
    assert row(engine, rid) == {"status": "cancelled", "cancel_reason": "staff_cancelled"}


def test_越權_他人404_其他員工403_訪客401(env):
    app, engine = env
    rid = seed(engine)
    assert cancel(app, "b@x.com", rid).status_code == 404
    for who in ("coach", "ops_manager", "sys_admin"):
        res = cancel(app, who, rid)
        assert res.status_code == 403 and code(res) == "FORBIDDEN", who
    res = cancel(app, "guest", rid)
    assert res.status_code == 401
    assert row(engine, rid)["status"] == "confirmed" and refunds(engine, rid) == []
    assert cancel(app, "a@x.com", 999_999).status_code == 404


@pytest.mark.rule("R6")
def test_重複送出_第二次422_只有一筆退款(env):
    app, engine = env
    rid = seed(engine)
    assert cancel(app, "a@x.com", rid).status_code == 200
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 422 and code(res) == "RESERVATION_NOT_CANCELLABLE"
    assert len(refunds(engine, rid)) == 1


@pytest.mark.rule("R6")
def test_退費期限天數來自規則參數_不寫死(env):
    app, engine = env
    sql = "UPDATE rule_parameter SET param_value=:v WHERE param_key='reservation_cancel_refund_days_before'"
    with engine.begin() as c:  # rule_parameter 不會被 truncate，測完務必還原
        c.execute(text(sql), {"v": "2"})
    try:
        set_now(app, datetime(2026, 11, 6, 12, 0, tzinfo=TZ))  # days_before=1 時仍全額，=2 時已超過期限
        rid = seed(engine)
        res = cancel(app, "a@x.com", rid)
        assert res.status_code == 200 and res.json()["refund_amount"] == 0 and refunds(engine, rid) == []
    finally:
        with engine.begin() as c:
            c.execute(text(sql), {"v": "1"})


def test_停權不影響取消_沒有停權檢查(env):
    # 停權屬 Epic 7；這裡只確認取消流程不依賴任何會員狀態欄位（會員無停權欄位時照常取消）
    app, engine = env
    rid = seed(engine)
    assert cancel(app, "a@x.com", rid).status_code == 200


@pytest.mark.rule("R6")
def test_退款失敗_整筆回滾_預約維持已確認(env):
    app, engine = env
    rid = seed(engine, paid=False)  # confirmed 但帳本沒有付款列 → refund 拋 NO_PAYMENT_TO_REFUND
    res = cancel(app, "a@x.com", rid)
    assert res.status_code == 422 and code(res) == "NO_PAYMENT_TO_REFUND"
    assert row(engine, rid) == {"status": "confirmed", "cancel_reason": None}


# ---- AC9：refund-preview ----

def preview(app, who, rid, source_type="reservation"):
    return client(app, who).get("/api/v1/payments/refund-preview", params={"source_type": source_type, "target": rid})


@pytest.mark.rule("R6")
def test_試算_前一天全額_當天0_待繳費0_且不寫入(env):
    app, engine = env
    rid = seed(engine)
    pend = seed(engine, hour=16, status="pending_payment", paid=False, deadline=at(USE, 15))
    with engine.connect() as c:
        before = c.execute(text("SELECT count(*) FROM payment")).scalar_one()
    res = preview(app, "a@x.com", rid)
    assert res.status_code == 200
    b = res.json()
    assert b["refundable_amount"] == 200 and b["paid_amount"] == 200 and b["basis"] == "full" and b["source_type"] == "reservation"
    assert b["refund_deadline"].startswith("2026-11-07T00:00:00")
    assert preview(app, "a@x.com", pend).json()["refundable_amount"] == 0
    assert preview(app, "a@x.com", pend).json()["basis"] == "unpaid"
    set_now(app, AT_DEADLINE)
    b = preview(app, "a@x.com", rid).json()
    assert b["refundable_amount"] == 0 and b["basis"] == "after_deadline"
    assert row(engine, rid)["status"] == "confirmed" and row(engine, pend)["status"] == "pending_payment"
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM payment")).scalar_one() == before


def test_試算_權限(env):
    app, engine = env
    rid = seed(engine)
    assert preview(app, "b@x.com", rid).status_code == 404  # 他人
    assert preview(app, "front_desk", rid).status_code == 200  # cancel_reservation_for_member
    assert preview(app, "front_desk", 999_999).status_code == 404
    for who in ("coach", "ops_manager", "sys_admin"):
        assert preview(app, who, rid).status_code == 403, who
    assert preview(app, "guest", rid).status_code == 401


def test_試算_已無法取消者拋取消的錯誤碼(env):
    app, engine = env
    done = seed(engine, status="completed")
    assert code(preview(app, "a@x.com", done)) == "RESERVATION_NOT_CANCELLABLE"
    started = seed(engine, hour=16)
    set_now(app, at(USE, 16))
    assert code(preview(app, "a@x.com", started)) == "CANCEL_AFTER_START"


# Story 6.3 起 refund-preview 也接受 member_ticket（見 test_ticket_refund.py），這裡只留仍不支援的類型
@pytest.mark.parametrize("source_type", ["enrollment", "bogus"])
def test_試算_來源類型只接受reservation與member_ticket_其他400_無權者仍先403(env, source_type):
    app, engine = env
    res = preview(app, "a@x.com", 1, source_type)
    assert res.status_code == 400 and code(res) == "VALIDATION_ERROR"
    assert preview(app, "front_desk", 1, source_type).status_code == 400
    assert preview(app, "coach", 1, source_type).status_code == 403
    assert preview(app, "guest", 1, source_type).status_code == 401


# ---- AC10：櫃台清單與 /reservations/me 的 cancellable ----

def counter(app, who, member_no):
    return client(app, who).get(f"/api/v1/counter/members/{member_no}/reservations")


def test_櫃台清單_只回未來與進行中_cancellable由後端算(env):
    app, engine = env
    set_now(app, at(USE, 14) + timedelta(minutes=10))
    confirmed = seed(engine, hour=16)  # 未來已確認
    pending = seed(engine, hour=18, status="pending_payment", paid=False, deadline=at(USE, 17))
    expired = seed(engine, hour=19, status="pending_payment", paid=False, deadline=at(USE, 10))  # 已逾期但還沒被排程取消
    in_use = seed(engine, hour=14, status="in_use")
    confirmed_started = seed(engine, hour=13)  # 已開始但仍是已確認：end_at 13:00+1h = 14:00 ≤ now → 已結束，不回
    completed = seed(engine, hour=8, status="completed")
    cancelled = seed(engine, hour=20, status="cancelled", reason="member_cancelled")
    other = seed(engine, email="b@x.com", hour=17)
    res = counter(app, "front_desk", member_no(engine, "a@x.com"))
    assert res.status_code == 200, res.text
    got = [(r["id"], r["status"], r["cancellable"]) for r in res.json()]
    assert got == [(in_use, "in_use", False), (confirmed, "confirmed", True), (pending, "pending_payment", True)]
    assert {confirmed_started, expired, completed, cancelled, other}.isdisjoint(i for i, _, _ in got)
    first = res.json()[0]
    assert first["venue"]["name"] == "羽球場A" and first["amount_payable"] == 200 and first["use_date"] == USE


def test_櫃台清單_已確認但已開始者cancellable為false(env):
    app, engine = env
    rid = seed(engine, hour=14)
    set_now(app, at(USE, 14) + timedelta(minutes=20))  # 開始後 20 分鐘，尚未結束
    (r,) = counter(app, "front_desk", member_no(engine, "a@x.com")).json()
    assert r["id"] == rid and r["status"] == "confirmed" and r["cancellable"] is False


def test_櫃台清單_權限與查無會員(env):
    app, engine = env
    mn = member_no(engine, "a@x.com")
    for who in ("a@x.com", "coach", "ops_manager", "sys_admin"):
        assert counter(app, who, mn).status_code == 403, who
    assert counter(app, "guest", mn).status_code == 401
    res = counter(app, "front_desk", "M999999")
    assert res.status_code == 404 and code(res) == "NOT_FOUND"
    assert counter(app, "front_desk", mn).json() == []


def test_我的預約_每筆帶cancellable_與櫃台同一判斷(env):
    app, engine = env
    ok = seed(engine, hour=16)
    started = seed(engine, hour=10)  # 已確認，開始時間已過
    done = seed(engine, hour=8, status="completed")
    set_now(app, at(USE, 10) + timedelta(minutes=5))
    res = client(app, "a@x.com").get("/api/v1/reservations/me")
    assert res.status_code == 200
    by_id = {r["id"]: r for r in res.json()}
    assert by_id[ok]["cancellable"] is True
    assert by_id[started]["cancellable"] is False and by_id[done]["cancellable"] is False
    # 4.10 既有欄位不變
    assert {"id", "status", "venue", "use_date", "start_at", "end_at", "amount_payable", "cancel_reason",
            "payment_deadline", "server_now", "checkin_window_minutes"} <= set(by_id[ok])


# ---- Code review 補強（Story 6.2）----

@pytest.mark.rule("R6")
def test_員工代取消待繳費_staff_cancelled_無退款(env):
    app, engine = env
    rid = seed(engine, status="pending_payment", paid=False, deadline=at(USE, 13))
    res = cancel(app, "front_desk", rid)
    assert res.status_code == 200
    assert res.json() == {"id": rid, "status": "cancelled", "cancel_reason": "staff_cancelled", "refund_amount": 0}
    assert row(engine, rid) == {"status": "cancelled", "cancel_reason": "staff_cancelled"}
    assert refunds(engine, rid) == [] and payments_count(engine, rid) == 0


@pytest.mark.parametrize("who", ["a@x.com", "front_desk"])
@pytest.mark.rule("R16")
def test_已過繳費期限的待繳費_取消回422_狀態不變_等於期限即逾期(env, who):
    app, engine = env
    rid = seed(engine, status="pending_payment", paid=False, deadline=at(USE, 10))
    set_now(app, at(USE, 10))  # now == payment_deadline：與付款一致，視為已逾期
    res = cancel(app, who, rid)
    assert res.status_code == 422 and code(res) == "RESERVATION_NOT_CANCELLABLE"
    assert res.json()["error"]["details"]["reservation_status"] == "pending_payment"
    assert row(engine, rid) == {"status": "pending_payment", "cancel_reason": None}
    assert refunds(engine, rid) == []
    set_now(app, at(USE, 10) - timedelta(seconds=1))  # 期限前 1 秒仍可取消
    assert cancel(app, who, rid).status_code == 200


def test_已過繳費期限的待繳費_試算回422(env):
    app, engine = env
    rid = seed(engine, status="pending_payment", paid=False, deadline=at(USE, 10))
    set_now(app, at(USE, 10))
    for who in ("a@x.com", "front_desk"):
        res = preview(app, who, rid)
        assert res.status_code == 422 and code(res) == "RESERVATION_NOT_CANCELLABLE", who
    set_now(app, at(USE, 10) - timedelta(seconds=1))
    assert preview(app, "a@x.com", rid).status_code == 200


def test_已過繳費期限的待繳費_我的預約cancellable為false(env):
    app, engine = env
    expired = seed(engine, hour=16, status="pending_payment", paid=False, deadline=at(USE, 10))
    live = seed(engine, hour=18, status="pending_payment", paid=False, deadline=at(USE, 11))
    set_now(app, at(USE, 10))
    by_id = {r["id"]: r for r in client(app, "a@x.com").get("/api/v1/reservations/me").json()}
    assert by_id[expired]["cancellable"] is False and by_id[expired]["status"] == "pending_payment"
    assert by_id[live]["cancellable"] is True


@pytest.mark.parametrize("status", ["completed", "cancelled", "in_use", "confirmed_started"])
def test_試算_他人的預約一律404_不洩漏狀態(env, status):
    app, engine = env
    if status == "confirmed_started":
        rid = seed(engine, hour=10)
        set_now(app, at(USE, 10))
    else:
        rid = seed(engine, status=status, reason="member_cancelled" if status == "cancelled" else None)
    res = preview(app, "b@x.com", rid)  # 乙看甲的預約
    assert res.status_code == 404 and code(res) == "NOT_FOUND"
    assert "reservation_status" not in res.text
    assert preview(app, "front_desk", rid).status_code in (200, 422)  # 員工不受本人限制
