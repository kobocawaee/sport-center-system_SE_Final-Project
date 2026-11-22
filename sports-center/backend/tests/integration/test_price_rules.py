"""Story 4.3：價格規則（POST／GET /price-rules）與身分別折扣維護（PUT／GET /category-discounts）。"""
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.domain.pricing import Slot, pick_price_rule, reservation_amount
from app.main import create_app
from app.modules.identity.public import get_discount_rate
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from app.platform.uow import open_uow
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
RULES, DISC = "/api/v1/price-rules", "/api/v1/category-discounts"
PW = "Abc12345"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]
NOW = datetime(2026, 11, 14, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    _clean_discounts(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for r in ROLES:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"),
                      {"r": r, "h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"),
                  {"h": h})
        c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                       "VALUES ('羽球場A','羽球場','reservation',4,'08:00','22:00','open',now())"))
    yield app, migrated_engine
    _clean_discounts(migrated_engine)
    truncate_business_tables(migrated_engine)


def _clean_discounts(engine):
    # category_discount 屬 KEEP_TABLES：只刪本測試新增的（保留 2000-01-01 預設列）
    with engine.begin() as c:
        c.execute(text("DELETE FROM category_discount WHERE effective_date > '2000-01-01'"))


def client(app, who):
    c = TestClient(app)
    if who == "guest":
        return c
    if who == "member":
        assert c.post("/api/v1/auth/member/login", json={"email": "m@x.com", "password": PW}).status_code == 200
    else:
        assert c.post("/api/v1/auth/staff/login", json={"username": who, "password": PW}).status_code == 200
    return c


def venue_id(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM venue")).scalar_one()


def rule(engine, **over):
    return {"venue_id": venue_id(engine), "time_type": "holiday", "price": 400, "effective_date": "2026-11-01", **over}


def rule_count(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM price_rule")).scalar_one()


def extra_discount_count(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM category_discount WHERE effective_date > '2000-01-01'")).scalar_one()


# ---- 價格規則 ----
def test_新增價格規則回201並附state(env):
    app, engine = env
    res = client(app, "ops_manager").post(RULES, json=rule(engine))
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["price"] == 400 and body["time_type"] == "holiday" and body["effective_date"] == "2026-11-01"
    assert body["state"] == "current"


def test_重複規則回409(env):
    app, engine = env
    om = client(app, "ops_manager")
    assert om.post(RULES, json=rule(engine)).status_code == 201
    res = om.post(RULES, json=rule(engine, price=500))
    assert res.status_code == 409 and res.json()["error"]["code"] == "PRICE_RULE_EXISTS"
    assert rule_count(engine) == 1


@pytest.mark.parametrize("over", [
    {"price": 0}, {"price": -5}, {"price": 1_000_001}, {"price": 1.5}, {"price": "200"},
    {"time_type": "weekend"}, {"time_type": ""}, {"effective_date": "2026/11/01"}, {"effective_date": "abc"},
    {"venue_id": 0}, {"venue_id": "x"},
])
def test_欄位不合法回400(env, over):
    app, engine = env
    res = client(app, "ops_manager").post(RULES, json=rule(engine, **over))
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert rule_count(engine) == 0


def test_缺欄位回400(env):
    app, engine = env
    assert client(app, "ops_manager").post(RULES, json={"venue_id": venue_id(engine)}).status_code == 400


def test_場地不存在回404(env):
    app, engine = env
    res = client(app, "ops_manager").post(RULES, json=rule(engine, venue_id=999999))
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_state每組依今天判定(env):
    app, engine = env
    om = client(app, "ops_manager")
    for d, p in [("2026-01-01", 200), ("2026-11-10", 250), ("2026-11-14", 260), ("2026-12-01", 300)]:
        assert om.post(RULES, json=rule(engine, time_type="weekday", price=p, effective_date=d)).status_code == 201
    assert om.post(RULES, json=rule(engine, time_type="holiday", price=400, effective_date="2026-11-20")).status_code == 201
    rows = om.get(RULES).json()
    by = {(r["time_type"], r["effective_date"]): r["state"] for r in rows}
    assert by[("weekday", "2026-01-01")] == "superseded"
    assert by[("weekday", "2026-11-10")] == "superseded"
    assert by[("weekday", "2026-11-14")] == "current"  # 生效日＝今天算已生效
    assert by[("weekday", "2026-12-01")] == "scheduled"
    assert by[("holiday", "2026-11-20")] == "scheduled"  # 該組沒有已生效者
    weekday_dates = [r["effective_date"] for r in rows if r["time_type"] == "weekday"]
    assert weekday_dates == sorted(weekday_dates, reverse=True)


def test_get可依場地篩選(env):
    app, engine = env
    om = client(app, "ops_manager")
    assert om.post(RULES, json=rule(engine)).status_code == 201
    assert len(om.get(RULES, params={"venue_id": venue_id(engine)}).json()) == 1
    assert om.get(RULES, params={"venue_id": 999999}).json() == []
    assert om.get(RULES, params={"venue_id": "abc"}).status_code == 400


class _Rule:  # 結構型別：滿足 PriceRuleLike
    def __init__(self, d):
        self.venue_id, self.time_type, self.price, self.effective_date = d["venue_id"], d["time_type"], d["price"], d["effective_date"]


def test_新增後計價函式取到新規則(env):
    app, engine = env
    om = client(app, "ops_manager")
    assert om.post(RULES, json=rule(engine, time_type="weekday", price=200, effective_date="2026-01-01")).status_code == 201
    assert om.post(RULES, json=rule(engine, time_type="weekday", price=250, effective_date="2026-11-10")).status_code == 201
    vid = venue_id(engine)
    with open_uow(engine, FixedClock(NOW)) as uow:
        rows = [dict(r) for r in uow.session.execute(text("SELECT venue_id, time_type, price, effective_date FROM price_rule")).mappings()]
    rules = [_Rule(d) for d in rows]
    assert pick_price_rule(rules, vid, "weekday", date(2026, 11, 9)).price == 200
    assert pick_price_rule(rules, vid, "weekday", date(2026, 11, 10)).price == 250
    slot = Slot(vid, datetime(2026, 11, 12, 17, 0, tzinfo=ZoneInfo("Asia/Taipei")))  # 週四 → weekday
    assert reservation_amount([slot], rules, Decimal("0.5")) == 125


@pytest.mark.parametrize("who,code", [("guest", 401), ("member", 403), ("front_desk", 403), ("coach", 403), ("sys_admin", 403)])
def test_價格規則權限(env, who, code):
    app, engine = env
    c = client(app, who)
    for res in (c.get(RULES), c.post(RULES, json=rule(engine))):
        assert res.status_code == code
        assert "venue_id" not in res.text and "price" not in res.text
    assert rule_count(engine) == 0


# ---- 身分別折扣 ----
def put(c, **over):
    return c.put(DISC, json={"category": "senior", "rate": "0.6", "effective_date": "2026-11-14", **over})


@pytest.mark.rule("R2")
def test_設定折扣新增一筆且之後生效(env):
    app, engine = env
    res = put(client(app, "ops_manager"))
    assert res.status_code == 200, res.text
    assert Decimal(res.json()["rate"]) == Decimal("0.60") and res.json()["state"] == "current"
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM category_discount WHERE category='senior'")).scalar_one() == 2
    with open_uow(engine, FixedClock(NOW)) as uow:
        assert get_discount_rate(uow, "senior", date(2026, 11, 14)) == Decimal("0.60")
        assert get_discount_rate(uow, "senior", date(2026, 11, 13)) == Decimal("0.50")  # 之前的使用日不變


def test_同日再設定覆寫不新增(env):
    app, engine = env
    om = client(app, "ops_manager")
    assert put(om).status_code == 200
    res = put(om, rate=0.7)
    assert res.status_code == 200 and Decimal(res.json()["rate"]) == Decimal("0.70")
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM category_discount WHERE category='senior'")).scalar_one() == 2


def test_未來生效日為scheduled且get附state(env):
    app, engine = env
    om = client(app, "ops_manager")
    assert put(om, effective_date="2026-12-01", rate="0.4").json()["state"] == "scheduled"
    rows = om.get(DISC).json()
    senior = {r["effective_date"]: r["state"] for r in rows if r["category"] == "senior"}
    assert senior == {"2026-12-01": "scheduled", "2000-01-01": "current"}
    assert {r["state"] for r in rows if r["category"] == "general"} == {"current"}


@pytest.mark.parametrize("rate", [0, "0", "1.01", -0.5, "-1", "0.555", "NaN", "Infinity", "abc", None])
def test_折扣率不合法回400(env, rate):
    app, engine = env
    res = put(client(app, "ops_manager"), rate=rate)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "abc" not in res.text and "0.555" not in res.text  # 錯誤訊息不含輸入值
    assert extra_discount_count(engine) == 0


@pytest.mark.parametrize("rate", ["1", "0.01", "1.00"])
def test_折扣率邊界合法(env, rate):
    app, _ = env
    assert put(client(app, "ops_manager"), rate=rate).status_code == 200


def test_未知身分別回400(env):
    app, _ = env
    assert put(client(app, "ops_manager"), category="vip").status_code == 400


def test_生效日為過去回422(env):
    app, engine = env
    res = put(client(app, "ops_manager"), effective_date="2026-11-13")
    assert res.status_code == 422 and res.json()["error"]["code"] == "PAST_EFFECTIVE_DATE"
    assert extra_discount_count(engine) == 0


def test_預設列不可被改(env):
    app, engine = env
    assert put(client(app, "ops_manager"), effective_date="2000-01-01", rate="0.9").status_code == 422
    with engine.connect() as c:
        assert c.execute(text("SELECT rate FROM category_discount WHERE category='senior' AND effective_date='2000-01-01'")).scalar_one() == Decimal("0.50")


@pytest.mark.parametrize("who,code", [("guest", 401), ("member", 403), ("front_desk", 403), ("coach", 403), ("sys_admin", 403)])
def test_折扣權限(env, who, code):
    app, engine = env
    c = client(app, who)
    assert put(c).status_code == code
    assert c.get(DISC).status_code == code
    assert extra_discount_count(engine) == 0
