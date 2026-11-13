"""Story 4.1：場地維護（POST／GET／PATCH /venues）。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/venues"
PW = "Abc12345"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]
BODY = {"name": "羽球場A", "venue_type": "羽球場", "usage_mode": "reservation", "capacity": 4,
        "open_time": "08:00", "close_time": "22:00", "status": "open"}


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for r in ROLES:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"),
                      {"r": r, "h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"),
                  {"h": h})
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def client(app, who):
    c = TestClient(app)
    if who == "guest":
        return c
    if who == "member":
        assert c.post("/api/v1/auth/member/login", json={"email": "m@x.com", "password": PW}).status_code == 200
    else:
        assert c.post("/api/v1/auth/staff/login", json={"username": who, "password": PW}).status_code == 200
    return c


def count(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM venue")).scalar_one()


def make(admin, **over):
    res = admin.post(URL, json={**BODY, **over})
    assert res.status_code == 201, res.text
    return res.json()


def test_新增成功並可查到_時間為HHMM(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin)
    assert v["open_time"] == "08:00" and v["close_time"] == "22:00" and v["status"] == "open" and v["capacity"] == 4
    res = client(app, "member").get(URL)
    assert res.status_code == 200 and [x["id"] for x in res.json()] == [v["id"]]


def test_缺欄位與非法值回400不建立(env):
    app, engine = env
    admin = client(app, "sys_admin")
    bad = [
        {k: v for k, v in BODY.items() if k != "name"},
        {**BODY, "usage_mode": "other"},
        {**BODY, "open_time": "22:00", "close_time": "08:00"},
        {**BODY, "open_time": "08:00", "close_time": "08:00"},
        {**BODY, "capacity": 0},
        {**BODY, "capacity": -3},
        {**BODY, "open_time": "8:00"},
        {**BODY, "status": "closed"},
    ]
    for b in bad:
        res = admin.post(URL, json=b)
        assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR", b
    assert count(engine) == 0


def test_類型正規化後去重(env):
    app, engine = env
    admin = client(app, "sys_admin")
    make(admin)
    make(admin, name="羽球場B", venue_type="羽球場 ")
    make(admin, name="羽球場C", venue_type="　羽球場　")  # 全形空白
    make(admin, name="羽球場D", venue_type="羽球場\n")
    types = {v["venue_type"] for v in admin.get(URL, params={"include_inactive": "true"}).json()}
    assert types == {"羽球場"}
    # 篩選也正規化
    assert len(admin.get(URL, params={"venue_type": "羽球場 "}).json()) == 4


def test_全形英文類型與半形視為同一類型(env):
    app, engine = env
    admin = client(app, "sys_admin")
    make(admin, name="B1", venue_type="Ｂadminton")
    make(admin, name="B2", venue_type="Badminton ")
    assert {v["venue_type"] for v in admin.get(URL).json()} == {"Badminton"}


def test_會員列表只含開放中(env):
    app, engine = env
    admin = client(app, "sys_admin")
    a = make(admin)
    b = make(admin, name="羽球場B")
    c = make(admin, name="羽球場C")
    assert admin.patch(f"{URL}/{b['id']}", json={"status": "maintenance"}).status_code == 200
    assert admin.patch(f"{URL}/{c['id']}", json={"status": "disabled"}).status_code == 200
    for who in ("member", "front_desk", "coach", "ops_manager", "sys_admin"):
        assert [v["id"] for v in client(app, who).get(URL).json()] == [a["id"]], who
    assert {v["status"] for v in admin.get(URL, params={"include_inactive": "true"}).json()} == {"open", "maintenance", "disabled"}


def test_usage_mode篩選(env):
    app, engine = env
    admin = client(app, "sys_admin")
    make(admin)
    make(admin, name="健身房", venue_type="健身房", usage_mode="entry", capacity=60)
    res = client(app, "member").get(URL, params={"usage_mode": "entry"})
    assert [v["name"] for v in res.json()] == ["健身房"]
    assert client(app, "member").get(URL, params={"usage_mode": "bad"}).status_code == 400


@pytest.mark.parametrize("who", ["member", "front_desk", "coach", "ops_manager"])
def test_無權者帶include_inactive一律403且先於其他參數驗證(env, who):
    app, engine = env
    make(client(app, "sys_admin"))
    c = client(app, who)
    for params in (
        {"include_inactive": "true"},
        {"include_inactive": "true", "usage_mode": "bad"},  # 其他參數非法也要先 403，不是 400
        {"include_inactive": "TRUE", "venue_type": "x" * 500},
        {"include_inactive": "1"},
    ):
        res = c.get(URL, params=params)
        assert res.status_code == 403, params
        assert res.json()["error"]["code"] == "FORBIDDEN" and res.json()["error"]["details"] == {}
        assert "羽球場A" not in res.text


def test_訪客一律401(env):
    app, engine = env
    g = client(app, "guest")
    assert g.get(URL).status_code == 401
    assert g.get(URL, params={"include_inactive": "true", "usage_mode": "bad"}).status_code == 401
    assert g.post(URL, json=BODY).status_code == 401
    assert g.patch(f"{URL}/1", json={"capacity": 3}).status_code == 401


@pytest.mark.parametrize("who", ["member", "front_desk", "coach", "ops_manager"])
def test_非管理員新增與修改403且不寫入(env, who):
    app, engine = env
    v = make(client(app, "sys_admin"))
    c = client(app, who)
    r1 = c.post(URL, json={**BODY, "name": "X"})
    r2 = c.patch(f"{URL}/{v['id']}", json={"capacity": 99})
    assert r1.status_code == 403 and r2.status_code == 403
    assert count(engine) == 1
    with engine.connect() as conn:
        assert conn.execute(text("SELECT capacity FROM venue")).scalar_one() == 4


def test_修改容量與時間並持久化(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin)
    res = admin.patch(f"{URL}/{v['id']}", json={"capacity": 6, "open_time": "09:30", "close_time": "21:00"})
    assert res.status_code == 200
    assert res.json()["capacity"] == 6 and res.json()["open_time"] == "09:30" and res.json()["close_time"] == "21:00"
    with engine.connect() as conn:
        row = conn.execute(text("SELECT capacity, open_time, close_time FROM venue")).one()
    assert row.capacity == 6 and str(row.open_time) == "09:30:00"


def test_修改單一時間欄位以合併值驗證(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin)
    for body in ({"close_time": "08:00"}, {"close_time": "07:00"}, {"open_time": "22:00"}, {"open_time": "23:00"}):
        res = admin.patch(f"{URL}/{v['id']}", json=body)
        assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR", body
    assert admin.get(URL).json()[0]["open_time"] == "08:00"


def test_修改的非法本文與不存在(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin)
    for body in ({}, {"capacity": 0}, {"usage_mode": "x"}, {"id": 9}, {"name": None}, {"created_at": "2020-01-01T00:00:00+08:00"}):
        assert admin.patch(f"{URL}/{v['id']}", json=body).status_code == 400, body
    res = admin.patch(f"{URL}/999999", json={"capacity": 3})
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_狀態可雙向切換(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin)
    for st in ("maintenance", "disabled", "open"):
        assert admin.patch(f"{URL}/{v['id']}", json={"status": st}).json()["status"] == st


def test_類型不分大小寫_沿用既有寫法(env):
    app, engine = env
    admin = client(app, "sys_admin")
    make(admin, name="B1", venue_type="Badminton")
    v2 = make(admin, name="B2", venue_type="badminton")  # 已有 Badminton：不產生新類型
    v3 = make(admin, name="B3", venue_type="ＢADMINTON ")  # NFKC＋大小寫皆不同
    assert v2["venue_type"] == "Badminton" and v3["venue_type"] == "Badminton"
    assert {v["venue_type"] for v in admin.get(URL).json()} == {"Badminton"}
    # 篩選不分大小寫
    assert len(admin.get(URL, params={"venue_type": "BADMINTON"}).json()) == 3
    # 修改類型同樣沿用既有寫法；既有資料不被改動
    other = make(admin, name="Y", venue_type="Yoga")
    res = admin.patch(f"{URL}/{other['id']}", json={"venue_type": "bADMINTON"})
    assert res.status_code == 200 and res.json()["venue_type"] == "Badminton"
    with engine.connect() as conn:
        assert conn.execute(text("SELECT venue_type FROM venue WHERE name='B1'")).scalar_one() == "Badminton"


def test_單獨使用的類型可以只改大小寫(env):
    app, engine = env
    admin = client(app, "sys_admin")
    v = make(admin, venue_type="yoga")
    res = admin.patch(f"{URL}/{v['id']}", json={"venue_type": "Yoga"})
    assert res.status_code == 200 and res.json()["venue_type"] == "Yoga"


def test_類型篩選參數驗證(env):
    app, engine = env
    admin = client(app, "sys_admin")
    make(admin)
    assert admin.get(URL + "?venue_type=%00").status_code == 400  # NUL 字元不再造成 500
    assert len(admin.get(URL, params={"venue_type": "   "}).json()) == 1  # 全空白視為未篩選
