"""Story 5.1：票種維護（POST／GET／PATCH /ticket-types）。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/ticket-types"
PW = "Abc12345"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]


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
        for name, mode in [("健身房", "entry"), ("泳池", "entry"), ("羽球場A", "reservation")]:
            c.execute(text(
                "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                "VALUES (:n,:n,:m,10,'06:00','22:00','open',now())"), {"n": name, "m": mode})
    ids = {}
    with migrated_engine.connect() as c:
        ids = {r[0]: r[1] for r in c.execute(text("SELECT name, id FROM venue"))}
    yield app, migrated_engine, ids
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


def body(ids, **over):
    return {"name": "健身房10次卡", "venue_id": ids["健身房"], "kind": "punch_card", "uses": 10,
            "valid_days": 90, "price": 1000, **over}


def make(om, ids, **over):
    res = om.post(URL, json=body(ids, **over))
    assert res.status_code == 201, res.text
    return res.json()


def test_新增計次卡_回傳含場地名稱(env):
    app, _, ids = env
    t = make(client(app, "ops_manager"), ids)
    assert t["venue_name"] == "健身房" and t["kind"] == "punch_card" and t["uses"] == 10
    assert t["valid_days"] == 90 and t["price"] == 1000 and t["status"] == "active"


def test_單次票與月票不帶次數(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    s = make(om, ids, name="單次", kind="single", uses=None, valid_days=1, price=150)
    m = make(om, ids, name="月票", kind="monthly", uses=None, valid_days=30, price=1500)
    assert s["uses"] is None and m["uses"] is None


@pytest.mark.parametrize(
    "over,field",
    [
        ({"uses": None}, "uses"),  # 計次卡缺次數
        ({"kind": "single"}, "uses"),  # 單次票帶次數
        ({"kind": "monthly"}, "uses"),  # 月票帶次數
        ({"valid_days": 0}, "valid_days"),
        ({"price": 0}, "price"),
        ({"name": "   "}, "name"),
        ({"venue_id": 99999}, "venue_id"),  # 場地不存在
    ],
)
def test_欄位違規回400_訊息不含輸入值(env, over, field):
    app, engine, ids = env
    res = client(app, "ops_manager").post(URL, json=body(ids, **over))
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert field in [f["field"] for f in res.json()["error"]["details"]["fields"]]
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM ticket_type")).scalar_one() == 0


def test_預約制場地回422(env):
    app, _, ids = env
    res = client(app, "ops_manager").post(URL, json=body(ids, venue_id=ids["羽球場A"]))
    assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_VENUE_NOT_ENTRY"


def test_維修中場地不擋(env):
    app, engine, ids = env
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status='maintenance' WHERE name='健身房'"))
    make(client(app, "ops_manager"), ids)


def test_PATCH合併違規_計次卡改月票未清次數回400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    t = make(om, ids)
    res = om.patch(f"{URL}/{t['id']}", json={"kind": "monthly"})
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    ok = om.patch(f"{URL}/{t['id']}", json={"kind": "monthly", "uses": None})
    assert ok.status_code == 200 and ok.json()["kind"] == "monthly" and ok.json()["uses"] is None
    # 月票改回計次卡須補次數
    assert om.patch(f"{URL}/{t['id']}", json={"kind": "punch_card"}).status_code == 400
    assert om.patch(f"{URL}/{t['id']}", json={"kind": "punch_card", "uses": 5}).json()["uses"] == 5


def test_PATCH改場地檢查入場制_不存在的票種404_空本文400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    t = make(om, ids)
    res = om.patch(f"{URL}/{t['id']}", json={"venue_id": ids["羽球場A"]})
    assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_VENUE_NOT_ENTRY"
    assert om.patch(f"{URL}/{t['id']}", json={"venue_id": 99999}).status_code == 400
    ok = om.patch(f"{URL}/{t['id']}", json={"venue_id": ids["泳池"]})
    assert ok.status_code == 200 and ok.json()["venue_name"] == "泳池"
    assert om.patch(f"{URL}/99999", json={"price": 5}).status_code == 404
    assert om.patch(f"{URL}/{t['id']}", json={}).status_code == 400
    assert om.patch(f"{URL}/{t['id']}", json={"price": None}).status_code == 400


def test_改價後GET反映新值(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    t = make(om, ids)
    assert om.patch(f"{URL}/{t['id']}", json={"price": 1200}).json()["price"] == 1200
    assert [x["price"] for x in om.get(URL).json()] == [1200]


def test_下架後會員的active清單不含_可再上架(env):
    app, _, ids = env
    om, member = client(app, "ops_manager"), client(app, "member")
    a = make(om, ids)
    b = make(om, ids, name="單次", kind="single", uses=None, valid_days=1, price=150)
    assert {x["id"] for x in member.get(URL, params={"status": "active"}).json()} == {a["id"], b["id"]}
    assert om.patch(f"{URL}/{a['id']}", json={"status": "inactive"}).json()["status"] == "inactive"
    assert [x["id"] for x in member.get(URL, params={"status": "active"}).json()] == [b["id"]]
    assert [x["id"] for x in om.get(URL, params={"status": "inactive"}).json()] == [a["id"]]
    assert {x["id"] for x in om.get(URL).json()} == {a["id"], b["id"]}
    assert om.patch(f"{URL}/{a['id']}", json={"status": "active"}).json()["status"] == "active"


def test_非管理者查全部或下架回403_權限先於參數驗證(env):
    app, _, ids = env
    make(client(app, "ops_manager"), ids)
    for who in ["member", "front_desk", "coach", "sys_admin"]:
        c = client(app, who)
        assert c.get(URL).status_code == 403
        assert c.get(URL, params={"status": "inactive"}).status_code == 403
        assert c.get(URL, params={"status": "bogus"}).status_code == 403
        assert c.get(URL, params={"status": "active"}).status_code == 200
    assert client(app, "ops_manager").get(URL, params={"status": "bogus"}).status_code == 400
    assert client(app, "guest").get(URL, params={"status": "active"}).status_code == 401


@pytest.mark.parametrize("who,code", [("front_desk", 403), ("coach", 403), ("sys_admin", 403), ("member", 403), ("guest", 401)])
def test_寫入權限只有營運主管(env, who, code):
    app, engine, ids = env
    t = make(client(app, "ops_manager"), ids)
    c = client(app, who)
    assert c.post(URL, json=body(ids, name="x")).status_code == code
    assert c.patch(f"{URL}/{t['id']}", json={"price": 5}).status_code == code
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*), max(price) FROM ticket_type")).one() == (1, 1000)
