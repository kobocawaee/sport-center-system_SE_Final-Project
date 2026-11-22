"""Story 4.5：POST /reservations 規則檢查鏈，與場地改狀態的未來預約檢查。"""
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
URL = "/api/v1/reservations"


def at(day: str, hour: int, minute: int = 0) -> datetime:
    y, m, d = (int(x) for x in day.split("-"))
    return datetime(y, m, d, hour, minute, tzinfo=TZ)


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('fd','front_desk','0900000000','front_desk',:h)"), {"h": h})
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('ad','sys_admin','0900000001','sys_admin',:h)"), {"h": h})
        for name, bd, phone, email, cat in [
            ("m", "2000-01-02", "0911111111", "m@x.com", "general"),
            ("s", "1950-01-02", "0922222222", "s@x.com", "senior"),
            ("o", "2000-01-02", "0933333333", "o@x.com", "general"),
        ]:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) VALUES (:n,:b,:p,:e,:h,:c)"),
                {"n": name, "b": bd, "p": phone, "e": email, "h": h, "c": cat},
            )
        for name, vt, mode, status in [
            ("羽球場A", "羽球場", "reservation", "open"),
            ("維修場", "羽球場", "reservation", "maintenance"),
            ("停用場", "羽球場", "reservation", "disabled"),
            ("健身房", "健身房", "entry", "open"),
        ]:
            c.execute(
                text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                     "VALUES (:n,:t,:m,4,'08:00','22:00',:s,now())"),
                {"n": name, "t": vt, "m": mode, "s": status},
            )
        for vname in ("羽球場A", "維修場", "停用場"):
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


def book(app, engine, who="m@x.com", venue="羽球場A", day="2026-11-05", hour=14, hours=1, minute=0):
    body = {"venue_id": vid(engine, venue), "start_at": at(day, hour, minute).isoformat(), "hours": hours}
    return client(app, who).post(URL, json=body)


def rows(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM reservation")).scalar_one()


def seed_reservation(engine, email, venue, day, hour, status="confirmed", hours=1, deadline=None, reason=None):
    start = at(day, hour)
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,cancel_reason,created_at) "
                 "VALUES (:m,:v,:d,:s,:e,:st,200,:dl,:r,now())"),
            {"m": mid(engine, email), "v": vid(engine, venue), "d": day, "s": start, "e": start + timedelta(hours=hours),
             "st": status, "dl": deadline, "r": reason},
        )


def code(res):
    return res.json()["error"]["code"]


@pytest.mark.rule("R16")
def test_平日預約_期限取較早者(env):
    app, engine = env
    res = book(app, engine, hours=2)
    assert res.status_code == 201, res.text
    b = res.json()
    assert b["status"] == "pending_payment" and b["amount_payable"] == 400 and b["use_date"] == "2026-11-05"
    assert b["payment_deadline"].startswith("2026-11-05T14:00") and b["server_now"].startswith("2026-11-05T10:00")
    assert b["venue"]["name"] == "羽球場A" and rows(engine) == 1


@pytest.mark.rule("R16")
def test_假日預約_期限24小時_假日價(env):
    app, engine = env
    res = book(app, engine, day="2026-11-07", hour=10)
    assert res.status_code == 201
    assert res.json()["amount_payable"] == 400 and res.json()["payment_deadline"].startswith("2026-11-06T10:00")


@pytest.mark.rule("R2")
def test_長者折扣(env):
    app, engine = env
    res = book(app, engine, who="s@x.com", hours=1)
    assert res.status_code == 201 and res.json()["amount_payable"] == 100


@pytest.mark.parametrize(
    "kw,expected",
    [
        ({"venue": "維修場"}, "VENUE_CLOSED"),
        ({"venue": "停用場"}, "VENUE_CLOSED"),
        ({"venue": "健身房"}, "VENUE_NOT_RESERVABLE"),
        ({"minute": 30}, "INVALID_SLOT"),
        ({"hour": 21, "hours": 2}, "OUTSIDE_OPENING_HOURS"),
        ({"hour": 23}, "OUTSIDE_OPENING_HOURS"),
        ({"hour": 7}, "OUTSIDE_OPENING_HOURS"),
        ({"day": "2026-11-20"}, "OUT_OF_WINDOW"),
        ({"hour": 10}, "SLOT_IN_PAST"),
        ({"day": "2026-11-04", "hour": 14}, "OUT_OF_WINDOW"),  # 同時窗口外與已過去 → 序位較前者
    ],
)
@pytest.mark.rule("R9")
def test_規則違反_回對應錯誤且無新列(env, kw, expected):
    app, engine = env
    res = book(app, engine, **kw)
    assert res.status_code == 422 and code(res) == expected, res.text
    assert rows(engine) == 0


@pytest.mark.parametrize("start_at,use_date,hour", [
    ("2026-11-06T10:00:00", "2026-11-06", 10),  # 沒帶時區 → 視為台北時間
    ("2026-11-06T02:00:00Z", "2026-11-06", 10),  # UTC 換算為台北 10:00
    ("2026-11-05T16:00:00Z", "2026-11-06", 0),  # UTC 傍晚換算後跨到台北隔天（00:00，營業時間外）
])
def test_start_at時區正規化(env, start_at, use_date, hour):
    app, engine = env
    res = client(app, "m@x.com").post(URL, json={"venue_id": vid(engine, "羽球場A"), "start_at": start_at, "hours": 1})
    if hour == 0:
        assert res.status_code == 422 and code(res) == "OUTSIDE_OPENING_HOURS" and rows(engine) == 0
        return
    assert res.status_code == 201, res.text
    with engine.connect() as c:
        row = c.execute(text("SELECT use_date::text, start_at FROM reservation")).one()
    assert row[0] == use_date and row[1].astimezone(TZ).hour == hour


def test_無價格規則_回422且不取消逾期待繳費(env):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                       "VALUES ('無價場','羽球場','reservation',4,'08:00','22:00','open',now())"))
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
                 "SELECT :m,id,'2026-11-05',:s,:e,'pending_payment',200,:dl,now() FROM venue WHERE name='無價場'"),
            {"m": mid(engine, "o@x.com"), "s": at("2026-11-05", 19), "e": at("2026-11-05", 20), "dl": NOW},
        )
    res = book(app, engine, venue="無價場", hour=19)
    assert res.status_code == 422 and code(res) == "NO_PRICE_RULE", res.text
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM reservation")).scalar_one() == "pending_payment"  # 回滾，舊列未被取消


@pytest.mark.rule("R2")
def test_折扣取建立當天_未來生效的折扣不套用(env):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("INSERT INTO category_discount (category, rate, effective_date) VALUES ('senior', 0.60, '2026-11-06')"))
    try:
        res = book(app, engine, who="s@x.com", day="2026-11-06", hour=10)  # 使用日 11/06 已生效 0.60，但建立當天是 11/05 → 仍 0.50
        assert res.status_code == 201 and res.json()["amount_payable"] == 100, res.text
    finally:
        with engine.begin() as c:  # category_discount 不會被 truncate，必須清掉
            c.execute(text("DELETE FROM category_discount WHERE effective_date = '2026-11-06'"))


def test_維修與停用的reason(env):
    app, engine = env
    assert book(app, engine, venue="維修場").json()["error"]["details"] == {"reason": "maintenance"}
    assert book(app, engine, venue="停用場").json()["error"]["details"] == {"reason": "disabled"}


def test_跨出開放時間帶開放時間(env):
    app, engine = env
    err = book(app, engine, hour=21, hours=2).json()["error"]
    assert err["details"] == {"open_time": "08:00", "close_time": "22:00"}


@pytest.mark.parametrize("status", ["pending_payment", "confirmed", "in_use", "completed"])
@pytest.mark.rule("R1")
def test_重疊回409(env, status):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 19, status=status,
                     deadline=at("2026-11-06", 10) if status == "pending_payment" else None)
    for hour, hours in [(19, 1), (18, 2)]:
        res = book(app, engine, hour=hour, hours=hours)
        assert res.status_code == 409 and code(res) == "RESERVATION_OVERLAP"
    res = book(app, engine, hour=19, minute=30)
    assert res.status_code == 422 and code(res) == "INVALID_SLOT"


@pytest.mark.rule("R1")
def test_頭尾相接與已取消可預約(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 19)
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 15, status="cancelled", reason="member_cancelled")
    assert book(app, engine, hour=18).status_code == 201
    assert book(app, engine, who="s@x.com", hour=20).status_code == 201  # 換會員：避免同日累計觸及 R10 上限
    assert book(app, engine, who="o@x.com", hour=15).status_code == 201


def test_惰性逾期_取消舊待繳費並成功(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 19, status="pending_payment", deadline=NOW)
    assert book(app, engine, hour=19).status_code == 201
    with engine.connect() as c:
        old = c.execute(text("SELECT status, cancel_reason FROM reservation WHERE member_id=:m"),
                        {"m": mid(engine, "o@x.com")}).one()
    assert tuple(old) == ("cancelled", "payment_timeout")


def test_未逾期的待繳費仍擋住(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 19, status="pending_payment",
                     deadline=NOW + timedelta(minutes=1))
    assert book(app, engine, hour=19).status_code == 409


def test_權限_訪客401_員工403(env):
    app, engine = env
    assert book(app, engine, who="guest").status_code == 401
    assert book(app, engine, who="front_desk").status_code == 403


def test_hours不合法回400(env):
    app, engine = env
    for hours in (0, -1, 25):
        assert book(app, engine, hours=hours).status_code == 400
    assert rows(engine) == 0


def test_場地改維修停用_有未來預約回409(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-06", 10, status="confirmed")
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-06", 12, status="pending_payment", deadline=at("2026-11-06", 12))
    admin = client(app, "sys_admin")
    v = vid(engine, "羽球場A")
    for status in ("maintenance", "disabled"):
        res = admin.patch(f"/api/v1/venues/{v}", json={"status": status})
        assert res.status_code == 409 and code(res) == "VENUE_HAS_FUTURE_RESERVATIONS"
        assert len(res.json()["error"]["details"]["reservations"]) == 2
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM venue WHERE id=:i"), {"i": v}).scalar_one() == "open"


def test_場地改狀態_只有已過去或已取消時成功(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 8, status="completed")  # 已過去
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-06", 10, status="cancelled", reason="member_cancelled")
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-06", 12, status="pending_payment", deadline=NOW)  # 已逾期
    res = client(app, "sys_admin").patch(f"/api/v1/venues/{vid(engine, '羽球場A')}", json={"status": "maintenance"})
    assert res.status_code == 200 and res.json()["status"] == "maintenance"


# ---- Story 4.6 每日預約上限（R10）----
D = "2026-11-06"


def add_venue(engine, name, vtype="羽球場"):
    with engine.begin() as c:
        c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                       "VALUES (:n,:t,'reservation',4,'08:00','22:00','open',now())"), {"n": name, "t": vtype})
        for tt, price in (("weekday", 200), ("holiday", 400)):
            c.execute(text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                           "SELECT id,:tt,:p,'2026-01-01',now() FROM venue WHERE name=:n"), {"tt": tt, "p": price, "n": name})


@pytest.mark.parametrize("hours,status", [(1, 201), (2, 201), (3, 422)])
@pytest.mark.rule("R10")
def test_R10_一次預約1_2_3小時(env, hours, status):
    app, engine = env
    res = book(app, engine, day=D, hour=10, hours=hours)
    assert res.status_code == status, res.text
    if status == 422:
        assert code(res) == "DAILY_CAP_EXCEEDED" and rows(engine) == 0
        assert res.json()["error"]["details"] == {
            "use_date": D, "venue_type": "羽球場", "booked_hours": 0, "requested_hours": 3, "cap_hours": 2}


@pytest.mark.rule("R10")
def test_R10_已有1小時_再1小時成功_再2小時失敗(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", D, 8)
    assert book(app, engine, day=D, hour=10, hours=2).status_code == 422
    assert book(app, engine, day=D, hour=10, hours=1).status_code == 201


@pytest.mark.parametrize("statuses", [
    ("pending_payment", "confirmed"), ("in_use", "confirmed"), ("completed", "confirmed"),
])
@pytest.mark.rule("R10")
def test_R10_各占用狀態都計入(env, statuses):
    app, engine = env
    for i, st in enumerate(statuses):
        seed_reservation(engine, "m@x.com", "羽球場A", D, 8 + i, status=st,
                         deadline=at(D, 20) if st == "pending_payment" else None)
    res = book(app, engine, day=D, hour=15)
    assert res.status_code == 422 and code(res) == "DAILY_CAP_EXCEEDED", res.text
    assert res.json()["error"]["details"]["booked_hours"] == 2


@pytest.mark.rule("R10")
def test_R10_不同類型_不同使用日_分別計算(env):
    app, engine = env
    add_venue(engine, "桌球室", "桌球室")
    seed_reservation(engine, "m@x.com", "羽球場A", D, 8, hours=2)
    assert book(app, engine, venue="桌球室", day=D, hour=10).status_code == 201
    assert book(app, engine, day="2026-11-07", hour=10).status_code == 201


@pytest.mark.rule("R10")
def test_R10_同類型不同場地合計(env):
    app, engine = env
    add_venue(engine, "羽球場C", "羽球場")
    seed_reservation(engine, "m@x.com", "羽球場A", D, 8, hours=2)
    assert code(book(app, engine, venue="羽球場C", day=D, hour=12)) == "DAILY_CAP_EXCEEDED"


@pytest.mark.rule("R10")
def test_R10_已取消與逾期待繳費不計入(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", D, 8, status="cancelled", reason="member_cancelled")
    seed_reservation(engine, "m@x.com", "羽球場A", D, 9, status="pending_payment", deadline=NOW)  # deadline ≤ now：逾期
    assert book(app, engine, day=D, hour=12, hours=2).status_code == 201


@pytest.mark.rule("R10")
def test_R10_他人的預約不計入(env):
    app, engine = env
    seed_reservation(engine, "o@x.com", "羽球場A", D, 8, hours=2)
    assert book(app, engine, day=D, hour=12, hours=2).status_code == 201


@pytest.mark.rule("R10")
def test_R10_規則參數上限改為3_第3小時成功(env):
    app, engine = env
    def set_cap(v):
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value=:v WHERE param_key='reservation_daily_cap_hours'"), {"v": v})
    set_cap("3")
    try:
        seed_reservation(engine, "m@x.com", "羽球場A", D, 8, hours=2)
        assert book(app, engine, day=D, hour=12).status_code == 201
    finally:
        set_cap("2")  # rule_parameter 不會被 truncate，必須還原


# ---- Story 10.4：補強 R1／R2／R9 邊界 ----
@pytest.mark.parametrize(
    "category,expected",
    [("general", 200), ("senior", 100), ("disabled", 100), ("local_resident", 160)],
    ids=["一般", "長者", "身障", "在地居民"],
)
@pytest.mark.rule("R11")
@pytest.mark.rule("R2")
def test_四種身分別_場地預約實付(env, category, expected):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("UPDATE member SET category=:c WHERE email='m@x.com'"), {"c": category})
    res = book(app, engine, day="2026-11-06", hour=14)
    assert res.status_code == 201 and res.json()["amount_payable"] == expected, res.text


@pytest.mark.parametrize(
    "day,status",
    [("2026-11-05", 201), ("2026-11-19", 201), ("2026-11-20", 422)],
    ids=["第0天", "第14天", "第15天"],
)
@pytest.mark.rule("R9")
def test_預約窗口_第0_14_15天_建立預約(env, day, status):
    app, engine = env
    res = book(app, engine, day=day, hour=14)
    assert res.status_code == status, res.text
    if status == 422:
        assert code(res) == "OUT_OF_WINDOW" and rows(engine) == 0


def _insert_span(engine, email, start, end):
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,created_at) "
                 "VALUES (:m,:v,'2026-11-06',:s,:e,'confirmed',200,now())"),
            {"m": mid(engine, email), "v": vid(engine, "羽球場A"), "s": start, "e": end},
        )


@pytest.mark.rule("R1")
def test_資料庫層_重疊1分鐘被擋_頭尾相接不擋(env):
    # 業務上只收整點，資料庫的 EXCLUDE 約束仍要在 1 分鐘重疊時擋下（最後防線）
    _, engine = env
    _insert_span(engine, "m@x.com", at("2026-11-06", 15), at("2026-11-06", 16))
    with pytest.raises(IntegrityError) as e:
        _insert_span(engine, "o@x.com", at("2026-11-06", 15, 59), at("2026-11-06", 16, 59))
    assert "ex_reservation_no_overlap" in str(e.value)
    _insert_span(engine, "o@x.com", at("2026-11-06", 16), at("2026-11-06", 17))  # 頭尾相接
