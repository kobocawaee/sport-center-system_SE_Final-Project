"""Story 6.4：場地改為維修中／停用時取消既有場地預約、全額退款、通知會員（PATCH /venues/{id}）。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.modules.venues.service as venue_service
from app.main import create_app
from app.modules.identity.notification_service import NotificationService
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
PW = "Abc12345"
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
EMAILS = [f"{c}@x.com" for c in "abcde"]
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]


def at(day: str, hour: int) -> datetime:
    y, m, d = (int(x) for x in day.split("-"))
    return datetime(y, m, d, hour, tzinfo=TZ)


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for role in ROLES:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"),
                {"r": role, "h": h},
            )
        for i, email in enumerate(EMAILS):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                {"n": f"會員{i}", "p": f"09{i:08d}", "e": email, "h": h},
            )
        c.execute(
            text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                 "VALUES ('羽球場A','羽球場','reservation',4,'06:00','22:00','open',now())")
        )
        for tt in ("weekday", "holiday"):
            c.execute(
                text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                     "SELECT id,:tt,200,'2026-01-01',now() FROM venue"),
                {"tt": tt},
            )
    yield app, migrated_engine
    register_notifier(NotificationService())
    truncate_business_tables(migrated_engine)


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


def scalar(engine, sql, **p):
    with engine.connect() as c:
        return c.execute(text(sql), p).scalar_one()


def mid(engine, email):
    return scalar(engine, "SELECT id FROM member WHERE email=:e", e=email)


def vid(engine):
    return scalar(engine, "SELECT id FROM venue WHERE name='羽球場A'")


def seed(engine, email, day="2026-11-07", hour=14, status="confirmed", paid=True, amount=200, deadline=None):
    """建立一筆預約；已確認（含已開始、完成等）且 `paid` 時同時寫一筆付款列。回傳預約 id。"""
    start = at(day, hour)
    m = mid(engine, email)
    with engine.begin() as c:
        rid = c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
                 "SELECT :m,id,:d,:s,:e,:st,:a,:dl,now() FROM venue LIMIT 1 RETURNING id"),
            {"m": m, "d": day, "s": start, "e": start + timedelta(hours=1), "st": status, "a": amount,
             "dl": deadline or (start - timedelta(hours=1))},
        ).scalar_one()
        if paid and status in ("confirmed", "in_use", "completed", "no_show"):
            c.execute(
                text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                     "VALUES (:m,'reservation',:s,:a,'payment','online_sim',:k,now())"),
                {"m": m, "s": rid, "a": amount, "k": f"k{rid}"},
            )
    return rid


def five(engine):
    """2 筆未來 pending_payment ＋ 3 筆未來 confirmed，分屬 5 位不同會員。回傳 id 列表（先 pending）。"""
    return [
        seed(engine, EMAILS[0], hour=10, status="pending_payment"),
        seed(engine, EMAILS[1], hour=11, status="pending_payment"),
        seed(engine, EMAILS[2], hour=12),
        seed(engine, EMAILS[3], hour=13),
        seed(engine, EMAILS[4], hour=14),
    ]


def patch(app, engine, body, who="sys_admin"):
    return client(app, who).patch(f"/api/v1/venues/{vid(engine)}", json=body)


def seen_of(res):
    return [{"id": r["id"], "status": r["status"]} for r in res.json()["error"]["details"]["reservations"]]


def code(res):
    return res.json()["error"]["code"]


def state(engine, rid):
    with engine.connect() as c:
        return dict(c.execute(text("SELECT status, cancel_reason FROM reservation WHERE id=:i"), {"i": rid}).mappings().one())


def refunds(engine, rid=None):
    sql = "SELECT source_id, amount, staff_id, member_id FROM payment WHERE type='refund'"
    if rid is not None:
        sql += f" AND source_id={int(rid)}"
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(sql + " ORDER BY id")).mappings().all()]


def notifications(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT member_id, event_type, content FROM notification ORDER BY id")).mappings().all()]


def venue_status(engine):
    return scalar(engine, "SELECT status FROM venue WHERE name='羽球場A'")


def assert_untouched(engine, ids, statuses):
    assert venue_status(engine) == "open"
    for rid, st in zip(ids, statuses):
        assert state(engine, rid) == {"status": st, "cancel_reason": None}
    assert refunds(engine) == [] and notifications(engine) == []


# ---- AC1 ----

@pytest.mark.parametrize("target", ["maintenance", "disabled"])
def test_AC1_未確認_409列出五筆_場地與預約不變(env, target):
    app, engine = env
    ids = five(engine)
    res = patch(app, engine, {"status": target})
    assert res.status_code == 409 and code(res) == "VENUE_HAS_FUTURE_RESERVATIONS"
    d = res.json()["error"]["details"]
    assert [r["id"] for r in d["reservations"]] == ids
    assert d["refund_total"] == 600
    first, third = d["reservations"][0], d["reservations"][2]
    assert first["status"] == "pending_payment" and first["refundable_amount"] == 0
    assert third["status"] == "confirmed" and third["refundable_amount"] == 200
    assert third["member"] == {"id": mid(engine, EMAILS[2]), "name": "會員2", "member_no": scalar(engine, "SELECT member_no FROM member WHERE email=:e", e=EMAILS[2])}
    assert third["use_date"] == "2026-11-07" and third["start_at"].startswith("2026-11-07T12:00") and third["end_at"].startswith("2026-11-07T13:00")
    assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)


def test_只帶confirm_沒有任何場地欄位_400(env):
    app, engine = env
    five(engine)
    res = patch(app, engine, {"confirm": True})
    assert res.status_code == 400 and code(res) == "VALIDATION_ERROR"


# ---- AC2、AC10 ----

@pytest.mark.parametrize("target,word", [("maintenance", "維修中"), ("disabled", "停用")])
@pytest.mark.rule("R6")
def test_AC2_確認後五筆取消_三筆全額退款_五位會員各一則通知_無違規(env, target, word):
    app, engine = env
    ids = five(engine)
    first = patch(app, engine, {"status": target})
    res = patch(app, engine, {"status": target, "confirm": True, "seen_reservations": seen_of(first)})
    assert res.status_code == 200 and res.json()["status"] == target
    assert venue_status(engine) == target
    for rid in ids:
        assert state(engine, rid) == {"status": "cancelled", "cancel_reason": "venue_closed"}
    admin_id = scalar(engine, "SELECT id FROM staff WHERE username='sys_admin'")
    for rid in ids[2:]:
        (r,) = refunds(engine, rid)
        assert r["amount"] == 200 and r["staff_id"] == admin_id
    assert refunds(engine, ids[0]) == [] and refunds(engine, ids[1]) == []
    assert scalar(engine, "SELECT count(*) FROM payment WHERE type='payment'") == 3  # 付款列不動
    notes = notifications(engine)
    assert sorted(n["member_id"] for n in notes) == sorted(mid(engine, e) for e in EMAILS)
    assert {n["event_type"] for n in notes} == {"reservation_venue_closed"}  # 沒有違規通知
    assert scalar(engine, "SELECT count(*) FROM violation") == 0  # R16：場地停用取消不記違規（資料庫斷言）
    assert all(word in n["content"] for n in notes)


def test_AC2_通知內容用更新後的場地名稱(env):
    app, engine = env
    seed(engine, EMAILS[0], hour=10)
    res = patch(app, engine, {"status": "maintenance", "name": "羽球場新名", "confirm": True})
    assert res.status_code == 200 and res.json()["name"] == "羽球場新名"
    (note,) = notifications(engine)
    assert "羽球場新名" in note["content"] and "羽球場A" not in note["content"]


def test_AC10_同一會員兩筆受影響預約_收到兩則通知(env):
    app, engine = env
    seed(engine, EMAILS[0], hour=10)
    seed(engine, EMAILS[0], hour=15, status="pending_payment")
    res = patch(app, engine, {"status": "maintenance", "confirm": True})
    assert res.status_code == 200
    notes = notifications(engine)
    assert [n["member_id"] for n in notes] == [mid(engine, EMAILS[0])] * 2
    assert any("10:00" in n["content"] for n in notes) and any("15:00" in n["content"] for n in notes)


# ---- AC3 ----

@pytest.mark.rule("R6")
def test_AC3_當天不足一天的已確認預約_仍全額退款(env):
    app, engine = env
    rid = seed(engine, EMAILS[0], day="2026-11-05", hour=14)  # 今天 14:00，距開始 4 小時
    res = patch(app, engine, {"status": "disabled", "confirm": True})  # 未帶 seen：略過比對
    assert res.status_code == 200
    (r,) = refunds(engine, rid)
    assert r["amount"] == 200 and state(engine, rid)["cancel_reason"] == "venue_closed"


# ---- AC4 ----

def test_AC4_已完成_已取消_使用中_已開始_已逾期待繳費_不受影響(env):
    app, engine = env
    ids = [
        seed(engine, EMAILS[0], day="2026-11-04", hour=9, status="completed"),
        seed(engine, EMAILS[0], day="2026-11-07", hour=9, status="cancelled", paid=False),
        seed(engine, EMAILS[1], day="2026-11-05", hour=9, status="in_use"),  # 進行中（依 AC4 不納入）
        seed(engine, EMAILS[2], day="2026-11-05", hour=8, status="confirmed"),  # 已開始
        seed(engine, EMAILS[3], day="2026-11-04", hour=7, status="no_show"),
        seed(engine, EMAILS[4], day="2026-11-07", hour=9, status="pending_payment", deadline=NOW - timedelta(minutes=1)),  # 已逾期
    ]
    before = [state(engine, i) for i in ids]
    res = patch(app, engine, {"status": "maintenance"})
    assert res.status_code == 200 and res.json()["status"] == "maintenance"
    assert [state(engine, i) for i in ids] == before
    assert refunds(engine) == [] and notifications(engine) == []


# ---- AC5 ----

@pytest.mark.rule("R6")
def test_AC5_退款失敗_整筆回滾(env):
    app, engine = env
    ids = five(engine)[:4]
    ids.append(seed(engine, EMAILS[4], hour=15, paid=False))  # 已確認但沒有付款列（帳本不可刪，故另建）：refund 拋 NO_PAYMENT_TO_REFUND
    res = patch(app, engine, {"status": "maintenance", "confirm": True})
    assert res.status_code == 422 and code(res) == "NO_PAYMENT_TO_REFUND"
    assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)


def test_AC5_通知失敗_整筆回滾(env):
    app, engine = env
    ids = five(engine)

    real = NotificationService()

    class Boom:
        calls = 0
        written = 0

        def notify(self, uow, member_id, event_type, payload):
            Boom.calls += 1
            if Boom.calls == 4:
                raise RuntimeError("notify down")
            real.notify(uow, member_id, event_type, payload)  # 前 3 則真的寫入同一交易，之後必須一併回滾
            Boom.written += 1

    register_notifier(Boom())
    c = client(app, "sys_admin")
    c = TestClient(app, raise_server_exceptions=False, cookies=c.cookies)
    res = c.patch(f"/api/v1/venues/{vid(engine)}", json={"status": "maintenance", "confirm": True})
    assert res.status_code == 500 and Boom.calls == 4 and Boom.written == 3
    assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)


# ---- AC6 ----

@pytest.mark.parametrize("body", [{"status": "disabled"}, {"status": "disabled", "confirm": True}])
def test_AC6_沒有未來預約_直接成功(env, body):
    app, engine = env
    res = patch(app, engine, body)
    assert res.status_code == 200 and res.json()["status"] == "disabled"
    assert notifications(engine) == [] and refunds(engine) == []


def test_改名稱或改回開放_不經取消流程(env):
    app, engine = env
    rid = seed(engine, EMAILS[0])
    assert patch(app, engine, {"name": "羽球場甲"}).status_code == 200
    assert state(engine, rid)["status"] == "confirmed"


# ---- AC7 ----

@pytest.mark.parametrize("who,status", [("guest", 401), ("a@x.com", 403), ("front_desk", 403), ("coach", 403), ("ops_manager", 403)])
def test_AC7_非系統管理員一律被拒(env, who, status):
    app, engine = env
    ids = five(engine)
    res = patch(app, engine, {"status": "maintenance", "confirm": True}, who=who)
    assert res.status_code == status
    assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)


# ---- AC8 ----

def test_AC8_維修中場地_查空檔與建立預約被拒(env):
    app, engine = env
    assert patch(app, engine, {"status": "maintenance"}).status_code == 200
    m = client(app, EMAILS[0])
    body = {"venue_id": vid(engine), "start_at": at("2026-11-06", 14).isoformat(), "hours": 1}
    res = m.post("/api/v1/reservations", json=body)
    assert res.status_code == 422 and code(res) == "VENUE_CLOSED" and res.json()["error"]["details"]["reason"] == "maintenance"
    assert m.get(f"/api/v1/venues/{vid(engine)}/slots", params={"use_date": "2026-11-06"}).status_code == 404  # 非開放場地不提供空檔（Story 4.4）


# ---- AC9：清單不一致 ----

def test_AC9_清單少一筆或多一筆_409新清單_不取消不退款(env):
    app, engine = env
    ids = five(engine)
    seen = seen_of(patch(app, engine, {"status": "maintenance"}))
    for wrong in (seen[:-1], seen + [{"id": 999999, "status": "confirmed"}]):
        res = patch(app, engine, {"status": "maintenance", "confirm": True, "seen_reservations": wrong})
        assert res.status_code == 409 and code(res) == "VENUE_HAS_FUTURE_RESERVATIONS"
        assert [r["id"] for r in res.json()["error"]["details"]["reservations"]] == ids
        assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)


@pytest.mark.rule("R6")
def test_AC9_待繳費在確認前被付款_409_重新確認後才取消並退款(env):
    app, engine = env
    ids = five(engine)
    seen = seen_of(patch(app, engine, {"status": "maintenance"}))  # 管理員看到 id0 為待繳費
    m = mid(engine, EMAILS[0])
    with engine.begin() as c:  # 確認前會員付款：待繳費 → 已確認
        c.execute(text("UPDATE reservation SET status='confirmed' WHERE id=:i"), {"i": ids[0]})
        c.execute(
            text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                 "VALUES (:m,'reservation',:s,200,'payment','online_sim','late',now())"),
            {"m": m, "s": ids[0]},
        )
    res = patch(app, engine, {"status": "maintenance", "confirm": True, "seen_reservations": seen})
    assert res.status_code == 409 and code(res) == "VENUE_HAS_FUTURE_RESERVATIONS"
    d = res.json()["error"]["details"]
    assert d["reservations"][0]["status"] == "confirmed" and d["refund_total"] == 800
    assert venue_status(engine) == "open" and refunds(engine) == [] and notifications(engine) == []
    assert state(engine, ids[0])["status"] == "confirmed"
    again = patch(app, engine, {"status": "maintenance", "confirm": True, "seen_reservations": seen_of(res)})
    assert again.status_code == 200
    assert sum(r["amount"] for r in refunds(engine)) == 800  # 實際退款＝管理員最後看到的總額


def test_AC9_第二步沒鎖到的會員出現_409新清單_不取消(env, monkeypatch):
    """鎖住 venue 後重讀出現第 ② 步沒鎖到的會員（模擬第一次讀取後才有人預約）：即使 confirm 與清單相符也回 409。"""
    app, engine = env
    ids = five(engine)
    real = venue_service.booking.list_affected_reservations
    calls = []

    def first_empty(uow, venue_id, *, for_update=False):
        calls.append(for_update)
        return [] if len(calls) == 1 else real(uow, venue_id, for_update=for_update)

    monkeypatch.setattr(venue_service.booking, "list_affected_reservations", first_empty)
    seen = [{"id": i, "status": s} for i, s in zip(ids, ["pending_payment"] * 2 + ["confirmed"] * 3)]
    res = patch(app, engine, {"status": "maintenance", "confirm": True, "seen_reservations": seen})
    assert res.status_code == 409 and code(res) == "VENUE_HAS_FUTURE_RESERVATIONS"
    assert len(res.json()["error"]["details"]["reservations"]) == 5 and calls == [False, True]
    assert_untouched(engine, ids, ["pending_payment"] * 2 + ["confirmed"] * 3)
