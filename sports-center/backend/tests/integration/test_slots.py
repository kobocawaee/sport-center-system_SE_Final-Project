"""Story 4.4：GET /venues/{id}/slots 場地空檔，與 reservation 表約束。"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)  # 星期四
PW = "Abc12345"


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
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('fd','front_desk','0900000000','front_desk',:h)"), {"h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"), {"h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) VALUES ('s','1950-01-02','0922222222','s@x.com',:h,'senior')"), {"h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('o','2000-01-02','0933333333','o@x.com',:h)"), {"h": h})
        for name, vt, mode, status in [
            ("羽球場A", "羽球場", "reservation", "open"),
            ("羽球場B", "羽球場", "reservation", "open"),
            ("桌球室", "桌球室", "reservation", "open"),
            ("維修場", "羽球場", "reservation", "maintenance"),
            ("健身房", "健身房", "entry", "open"),
        ]:
            c.execute(
                text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                     "VALUES (:n,:t,:m,4,'08:00','22:00',:s,now())"),
                {"n": name, "t": vt, "m": mode, "s": status},
            )
        for vname in ("羽球場A", "羽球場B"):
            for tt, price in (("weekday", 200), ("holiday", 400)):
                c.execute(
                    text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                         "SELECT id,:tt,:p,'2026-01-01',now() FROM venue WHERE name=:n"),
                    {"tt": tt, "p": price, "n": vname},
                )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def vid(engine, name):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM venue WHERE name=:n"), {"n": name}).scalar_one()


def mid(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM member WHERE email=:e"), {"e": email}).scalar_one()


def client(app, who):
    c = TestClient(app)
    if who == "guest":
        return c
    if who.endswith("@x.com"):
        assert c.post("/api/v1/auth/member/login", json={"email": who, "password": PW}).status_code == 200
    else:
        assert c.post("/api/v1/auth/staff/login", json={"username": who, "password": PW}).status_code == 200
    return c


def reserve(engine, email, venue, day, hour, status="confirmed", hours=1, deadline=None, reason=None):
    start = at(day, hour)
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,cancel_reason,created_at) "
                 "VALUES (:m,:v,:d,:s,:e,:st,200,:dl,:r,now())"),
            {"m": mid(engine, email), "v": vid(engine, venue), "d": day, "s": start, "e": start + timedelta(hours=hours),
             "st": status, "dl": deadline, "r": reason},
        )


def slots(app, engine, venue, day, who="m@x.com"):
    res = client(app, who).get(f"/api/v1/venues/{vid(engine, venue)}/slots", params={"use_date": day})
    return res


def by_hour(body):
    return {int(s["start_at"][11:13]): s for s in body["slots"]}


@pytest.mark.rule("R9")
def test_窗口邊界(env):
    app, engine = env
    c = client(app, "m@x.com")
    v = vid(engine, "羽球場A")
    for day, code in [("2026-11-05", 200), ("2026-11-19", 200), ("2026-11-20", 422), ("2026-11-04", 422)]:
        res = c.get(f"/api/v1/venues/{v}/slots", params={"use_date": day})
        assert res.status_code == code, (day, res.text)
        if code == 422:
            err = res.json()["error"]
            assert err["code"] == "OUT_OF_WINDOW"
            assert err["details"] == {"today": "2026-11-05", "window_days": 14}  # 前端據此重設日期選擇器
        else:
            body = res.json()
            assert body["today"] == "2026-11-05" and body["window_days"] == 14


@pytest.mark.parametrize("params", [{}, {"use_date": "2026/11/05"}, {"use_date": "abc"}])
def test_use_date格式錯回400(env, params):
    app, engine = env
    res = client(app, "m@x.com").get(f"/api/v1/venues/{vid(engine, '羽球場A')}/slots", params=params)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_server_now與繳費期限小時數(env):
    app, engine = env
    body = slots(app, engine, "羽球場A", "2026-11-06").json()
    assert datetime.fromisoformat(body["server_now"]) == NOW and body["server_now"].endswith("+08:00")
    assert body["payment_deadline_hours"] == 24
    def set_hours(v):
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value = :v WHERE param_key = 'payment_deadline_hours'"), {"v": v})
    set_hours("12")
    try:
        assert slots(app, engine, "羽球場A", "2026-11-06").json()["payment_deadline_hours"] == 12
    finally:
        set_hours("24")  # rule_parameter 不會被 truncate，必須還原


def test_已訂與已過去與開放時間外(env):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-05", 19)
    body = slots(app, engine, "羽球場A", "2026-11-05").json()
    s = by_hour(body)
    assert len(body["slots"]) == 24
    assert s[19]["status"] == "booked" and s[19]["amount"] is None
    for h in [0, 7, 22, 23]:  # 開放時間外：closed
        assert s[h]["status"] == "closed" and s[h]["amount"] is None, h
    for h in [8, 9, 10]:  # 開放時間內、已開始（10:00 ≤ 現在）或已過去：ended
        assert s[h]["status"] == "ended" and s[h]["amount"] is None, h
    for h in [11, 12, 17, 18, 20, 21]:
        assert s[h]["status"] == "available" and s[h]["amount"] == 200, h
    assert body["venue"]["open_time"] == "08:00" and body["venue"]["close_time"] == "22:00"


def test_已結束_隨Clock前進而增加_未來日全為available或closed(env):
    app, engine = env
    app.state.clock.set(at("2026-11-05", 15))  # 15:00 整：開始時間 ≤ 現在 → ended
    s = by_hour(slots(app, engine, "羽球場A", "2026-11-05").json())
    assert [s[h]["status"] for h in (14, 15, 16)] == ["ended", "ended", "available"]
    assert s[16]["amount"] == 200
    app.state.clock.set(at("2026-11-05", 23))  # 開放時間外的過去仍是 closed，不是 ended
    s = by_hour(slots(app, engine, "羽球場A", "2026-11-05").json())
    assert s[22]["status"] == "closed" and s[21]["status"] == "ended" and s[7]["status"] == "closed"
    future = by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())
    assert not any(x["status"] == "ended" for x in future.values())


def test_過去的已預約格仍顯示booked(env):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-05", 9)
    assert by_hour(slots(app, engine, "羽球場A", "2026-11-05").json())[9]["status"] == "booked"


@pytest.mark.rule("R16")
def test_待繳費逾期視為available_未逾期仍booked(env):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15, status="pending_payment", deadline=NOW - timedelta(minutes=1))
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 16, status="pending_payment", deadline=NOW + timedelta(minutes=30))
    s = by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())
    assert s[15]["status"] == "available"
    assert s[16]["status"] == "booked"


@pytest.mark.parametrize("status", ["in_use", "completed", "confirmed"])
@pytest.mark.rule("R1")
def test_使用中與已完成仍占時段(env, status):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15, status=status)
    assert by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())[15]["status"] == "booked"


@pytest.mark.rule("R1")
def test_多小時預約涵蓋的每個整點都是booked(env):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15, hours=2)  # 15:00–17:00
    s = by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())
    assert [s[h]["status"] for h in (14, 15, 16, 17)] == ["available", "booked", "booked", "available"]
    assert s[15]["amount"] is None and s[16]["amount"] is None


@pytest.mark.rule("R1")
def test_已取消與未出席不占時段(env):
    app, engine = env
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15, status="cancelled", reason="member_cancelled")
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 16, status="no_show")
    s = by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())
    assert s[15]["status"] == "available" and s[16]["status"] == "available"


@pytest.mark.rule("R11")
@pytest.mark.rule("R2")
def test_身分別金額(env):
    app, engine = env
    # 11-05 週四（平日）、11-07 週六（假日）
    gen = by_hour(slots(app, engine, "羽球場A", "2026-11-05").json())
    sen = by_hour(slots(app, engine, "羽球場A", "2026-11-05", who="s@x.com").json())
    assert (gen[17]["amount"], sen[17]["amount"]) == (200, 100)
    gen = by_hour(slots(app, engine, "羽球場A", "2026-11-07").json())
    sen = by_hour(slots(app, engine, "羽球場A", "2026-11-07", who="s@x.com").json())
    assert (gen[17]["amount"], sen[17]["amount"]) == (400, 200)


def test_無價格規則該場地全格closed_他場地不受影響(env):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("DELETE FROM price_rule WHERE venue_id = :v"), {"v": vid(engine, "羽球場B")})
    b = by_hour(slots(app, engine, "羽球場B", "2026-11-06").json())
    assert all(x["status"] == "closed" and x["amount"] is None for x in b.values())  # 未來日、無價格規則仍為 closed
    a = by_hour(slots(app, engine, "羽球場A", "2026-11-06").json())
    assert a[12]["status"] == "available"


@pytest.mark.rule("R10")
def test_booked_hours依會員使用日同類型合計(env):
    app, engine = env
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 15, status="pending_payment", deadline=NOW + timedelta(minutes=30))
    reserve(engine, "m@x.com", "羽球場B", "2026-11-06", 16)  # 同類型、不同場地：計入
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 17, status="cancelled", reason="member_cancelled")  # 不計
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 18, status="pending_payment", deadline=NOW - timedelta(minutes=1))  # 逾期不計
    reserve(engine, "m@x.com", "羽球場A", "2026-11-08", 15)  # 他日不計
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 19)  # 他人不計
    reserve(engine, "m@x.com", "桌球室", "2026-11-06", 15)  # 他類型不計
    body = slots(app, engine, "羽球場A", "2026-11-06").json()
    assert body["booked_hours"] == 2 and body["cap_hours"] == 2


def test_booked_hours多小時預約依實際時數加總(env):
    app, engine = env
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 15, hours=2)  # 2 小時
    reserve(engine, "m@x.com", "羽球場B", "2026-11-06", 19, hours=3)  # 同類型他場地、3 小時
    body = slots(app, engine, "羽球場A", "2026-11-06").json()
    assert body["booked_hours"] == 5


def test_booked_hours不分類型大小寫(env):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET venue_type='Badminton' WHERE name='羽球場A'"))
        c.execute(text("UPDATE venue SET venue_type='badminton' WHERE name='羽球場B'"))
    reserve(engine, "m@x.com", "羽球場B", "2026-11-06", 16)
    assert slots(app, engine, "羽球場A", "2026-11-06").json()["booked_hours"] == 1


@pytest.mark.parametrize("name", ["維修場", "健身房"])
def test_非開放或非預約制回404(env, name):
    app, engine = env
    res = slots(app, engine, name, "2026-11-06")
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_場地不存在回404(env):
    app, _ = env
    res = client(app, "m@x.com").get("/api/v1/venues/999999/slots", params={"use_date": "2026-11-06"})
    assert res.status_code == 404


def test_權限_訪客401_員工403(env):
    app, engine = env
    assert slots(app, engine, "羽球場A", "2026-11-06", who="guest").status_code == 401
    res = slots(app, engine, "羽球場A", "2026-11-06", who="front_desk")
    assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN"


def test_場地清單依類型查詢不含維修中場地(env):
    app, _ = env
    res = client(app, "m@x.com").get("/api/v1/venues", params={"venue_type": "羽球場"})
    assert res.status_code == 200
    assert sorted(v["name"] for v in res.json()) == ["羽球場A", "羽球場B"]


# ---- reservation 表約束 ----
@pytest.mark.rule("R1")
def test_EXCLUDE擋下同場地重疊的占時段預約(env):
    _, engine = env
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 15)
    with pytest.raises(IntegrityError) as e:
        reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15, hours=2)
    assert "ex_reservation_no_overlap" in str(e.value)
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 16)  # 相鄰（[) 半開區間）不衝突
    reserve(engine, "o@x.com", "羽球場B", "2026-11-06", 15)  # 他場地不衝突


@pytest.mark.rule("R1")
def test_已取消的預約不占EXCLUDE(env):
    _, engine = env
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 15, status="cancelled", reason="payment_timeout")
    reserve(engine, "o@x.com", "羽球場A", "2026-11-06", 15)


@pytest.mark.parametrize("kw,constraint", [
    ({"status": "weird"}, "ck_reservation_status"),
    ({"status": "cancelled", "reason": "bogus"}, "ck_reservation_cancel_reason"),
    ({"status": "pending_payment", "deadline": None}, "ck_reservation_deadline"),
    ({"hours": 0}, "ck_reservation_time_order"),
])
def test_reservation_CHECK(env, kw, constraint):
    _, engine = env
    with pytest.raises(IntegrityError) as e:
        reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 15, **kw)
    assert constraint in str(e.value)


def test_use_date須與start_at台北日期一致(env):
    _, engine = env
    with pytest.raises(IntegrityError) as e, engine.begin() as c:
        c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,created_at) "
                 "VALUES (:m,:v,'2026-11-07',:s,:e,'confirmed',200,now())"),
            {"m": mid(engine, "m@x.com"), "v": vid(engine, "羽球場A"), "s": at("2026-11-06", 0), "e": at("2026-11-06", 1)},
        )
    assert "ck_reservation_use_date" in str(e.value)
    reserve(engine, "m@x.com", "羽球場A", "2026-11-06", 0)  # 台北 00:00（UTC 前一天）仍合法
