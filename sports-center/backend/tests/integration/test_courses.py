"""Story 8.1：課程維護（GET／POST／PATCH /courses）與教練下拉（GET /coaches）。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/courses"
PW = "Abc12345"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]
VENUES = [("韻律教室", "course", 20), ("小教室", "course", 10), ("羽球場A", "reservation", 4), ("健身房", "entry", 60)]
FUTURE = "date_trunc('hour', now()) + interval '3 days'"
NEXT_DAY = FUTURE + " + interval '1 day'"


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for r in ROLES:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"),
                      {"r": r, "h": h})
        for u, name, status in [("c01", "教練一", "active"), ("c02", "教練二", "active"), ("c_off", "停用教練", "disabled")]:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash,status) VALUES (:n,'coach','0900000000',:u,:h,:s)"),
                      {"n": name, "u": u, "h": h, "s": status})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"),
                  {"h": h})
        for name, mode, cap in VENUES:
            c.execute(text(
                "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                "VALUES (:n,:n,:m,:cap,'08:00','22:00','open',now())"), {"n": name, "m": mode, "cap": cap})
    with migrated_engine.connect() as c:
        ids = {r[0]: r[1] for r in c.execute(text("SELECT username, id FROM staff"))}
        ids.update({r[0]: r[1] for r in c.execute(text("SELECT name, id FROM venue"))})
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
    return {"name": "瑜珈入門", "coach_id": ids["c01"], "classroom_id": ids["韻律教室"], "seat_limit": 2,
            "price": 400, "description": "入門課", **over}


def make(om, ids, **over):
    res = om.post(URL, json=body(ids, **over))
    assert res.status_code == 201, res.text
    return res.json()


def add_session(engine, course_id, coach_id, room_id, start, hours=1, status="open"):
    """start 為 SQL 時間運算式。回傳場次 id。"""
    with engine.begin() as c:
        return c.execute(text(
            "INSERT INTO course_session(course_id,classroom_id,coach_id,session_date,start_at,end_at,status,created_at) "
            f"SELECT :c,:r,:k,(s AT TIME ZONE 'Asia/Taipei')::date,s,s + interval '{hours} hours',:st,now() "
            f"FROM (SELECT {start} AS s) x RETURNING id"),
            {"c": course_id, "r": room_id, "k": coach_id, "st": status}).scalar_one()


def session_row(engine, sid):
    with engine.connect() as c:
        return tuple(c.execute(text("SELECT coach_id, classroom_id, status FROM course_session WHERE id=:i"), {"i": sid}).one())


def test_新增課程_201_上架_含教練與教室名稱(env):
    app, _, ids = env
    c = make(client(app, "ops_manager"), ids)
    assert c["status"] == "active" and c["name"] == "瑜珈入門" and c["price"] == 400 and c["seat_limit"] == 2
    assert c["coach_name"] == "教練一" and c["classroom_name"] == "韻律教室" and c["description"] == "入門課"


def test_說明可省略(env):
    app, _, ids = env
    b = body(ids)
    del b["description"]
    res = client(app, "ops_manager").post(URL, json=b)
    assert res.status_code == 201 and res.json()["description"] is None


@pytest.mark.parametrize("bad", ["front_desk", "sys_admin", "c_off", None])
def test_教練欄位須是啟用中的coach_新增(env, bad):
    app, _, ids = env
    coach_id = ids[bad] if bad else 999999
    res = client(app, "ops_manager").post(URL, json=body(ids, coach_id=coach_id))
    assert res.status_code == 422 and res.json()["error"]["code"] == "INVALID_COACH", res.text


def test_修改時教練不合格被擋_合格可改(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    for bad in (ids["c_off"], ids["front_desk"]):
        res = om.patch(f"{URL}/{c['id']}", json={"coach_id": bad})
        assert res.status_code == 422 and res.json()["error"]["code"] == "INVALID_COACH"
    assert om.patch(f"{URL}/{c['id']}", json={"coach_id": ids["c02"]}).status_code == 200


def test_教練日後停用_只改價格不被擋(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    with engine.begin() as conn:
        conn.execute(text("UPDATE staff SET status='disabled' WHERE id=:i"), {"i": ids["c01"]})
    assert om.patch(f"{URL}/{c['id']}", json={"price": 500}).status_code == 200


@pytest.mark.parametrize("room", ["羽球場A", "健身房"])
def test_教室須為課程制(env, room):
    app, _, ids = env
    res = client(app, "ops_manager").post(URL, json=body(ids, classroom_id=ids[room]))
    assert res.status_code == 422 and res.json()["error"]["code"] == "COURSE_VENUE_NOT_CLASSROOM"


def test_教室不存在_400(env):
    app, _, ids = env
    res = client(app, "ops_manager").post(URL, json=body(ids, classroom_id=999999))
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert res.json()["error"]["details"]["fields"][0]["field"] == "classroom_id"


def test_PATCH教室不存在_400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = om.patch(f"{URL}/{c['id']}", json={"classroom_id": 999999})
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert res.json()["error"]["details"]["fields"][0]["field"] == "classroom_id"


def test_名額邊界_21失敗_20成功(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    res = om.post(URL, json=body(ids, seat_limit=21))
    assert res.status_code == 422 and res.json()["error"]["code"] == "SEAT_LIMIT_EXCEEDS_CAPACITY"
    assert om.post(URL, json=body(ids, seat_limit=20)).status_code == 201


def test_只改名額或只改教室也檢查容量(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids, seat_limit=15)
    res = om.patch(f"{URL}/{c['id']}", json={"seat_limit": 21})
    assert res.status_code == 422 and res.json()["error"]["code"] == "SEAT_LIMIT_EXCEEDS_CAPACITY"
    res = om.patch(f"{URL}/{c['id']}", json={"classroom_id": ids["小教室"]})  # 容量 10 < 名額 15
    assert res.status_code == 422 and res.json()["error"]["code"] == "SEAT_LIMIT_EXCEEDS_CAPACITY"
    assert om.get(URL).json()[0]["classroom_id"] == ids["韻律教室"]  # 未被改動
    res = om.patch(f"{URL}/{c['id']}", json={"classroom_id": ids["小教室"], "seat_limit": 10})
    assert res.status_code == 200 and res.json()["classroom_name"] == "小教室"


def test_改成非課程制教室被擋(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    res = om.patch(f"{URL}/{c['id']}", json={"classroom_id": ids["羽球場A"]})
    assert res.status_code == 422 and res.json()["error"]["code"] == "COURSE_VENUE_NOT_CLASSROOM"


@pytest.mark.parametrize(
    "over",
    [{"name": "   "}, {"price": 0}, {"seat_limit": 0}, {"price": "400"}, {"seat_limit": 1.5}, {"coach_id": 0}],
)
def test_欄位違規_400(env, over):
    app, _, ids = env
    res = client(app, "ops_manager").post(URL, json=body(ids, **over))
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_PATCH多餘欄位_空本文_null都是400(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    for b in ({}, {"unknown": 1}, {"price": None}, {"name": None}, {"status": "x"}):
        assert om.patch(f"{URL}/{c['id']}", json=b).status_code == 400, b
    res = om.patch(f"{URL}/{c['id']}", json={"description": None})
    assert res.status_code == 200 and res.json()["description"] is None


def test_PATCH不存在_404(env):
    app, _, _ = env
    assert client(app, "ops_manager").patch(f"{URL}/999999", json={"price": 1}).status_code == 404


def test_改教練衝突_409_列出衝突場次_全部不變(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)  # C01，韻律教室
    b = make(om, ids, name="飛輪", coach_id=ids["c02"], classroom_id=ids["小教室"], seat_limit=5)
    s1 = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], FUTURE)
    s2 = add_session(engine, a["id"], ids["c01"], ids["韻律教室"], NEXT_DAY)  # 第二場沒有衝突，但也要一起回滾
    other = add_session(engine, b["id"], ids["c02"], ids["小教室"], FUTURE)  # C02 同時段已有其他課程場次
    res = om.patch(f"{URL}/{a['id']}", json={"coach_id": ids["c02"], "price": 999})
    assert res.status_code == 409 and res.json()["error"]["code"] == "COURSE_SCHEDULE_CONFLICT", res.text
    d = res.json()["error"]["details"]
    assert d["context"] == "course_update"
    assert [(x["id"], x["course_name"], x["reason"]) for x in d["sessions"]] == [(other, "飛輪", "coach")]
    first = om.get(URL).json()[0]
    assert first["coach_id"] == ids["c01"] and first["price"] == 400  # 課程不變
    assert session_row(engine, s1)[0] == ids["c01"] and session_row(engine, s2)[0] == ids["c01"]  # 場次皆不變


def test_改教室衝突_原因為classroom(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids, seat_limit=5)
    b = make(om, ids, name="飛輪", coach_id=ids["c02"], classroom_id=ids["小教室"], seat_limit=5)
    add_session(engine, a["id"], ids["c01"], ids["韻律教室"], FUTURE)
    other = add_session(engine, b["id"], ids["c02"], ids["小教室"], FUTURE)
    res = om.patch(f"{URL}/{a['id']}", json={"classroom_id": ids["小教室"]})
    assert res.status_code == 409
    assert [(x["id"], x["reason"]) for x in res.json()["error"]["details"]["sessions"]] == [(other, "classroom")]


def test_改教練無衝突_同步未來open場次_過去與停課不動(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    future = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE)
    past = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], "now() - interval '3 days'")
    cancelled = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], NEXT_DAY, status="cancelled")
    res = om.patch(f"{URL}/{c['id']}", json={"coach_id": ids["c02"], "classroom_id": ids["小教室"], "seat_limit": 10})
    assert res.status_code == 200, res.text
    assert res.json()["coach_name"] == "教練二" and res.json()["classroom_name"] == "小教室"
    assert session_row(engine, future)[:2] == (ids["c02"], ids["小教室"])
    assert session_row(engine, past)[:2] == (ids["c01"], ids["韻律教室"])
    assert session_row(engine, cancelled)[:2] == (ids["c01"], ids["韻律教室"])


def test_只改價格或名稱不動場次(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    sid = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE)
    assert om.patch(f"{URL}/{c['id']}", json={"price": 800, "name": "新名稱"}).status_code == 200
    assert session_row(engine, sid)[:2] == (ids["c01"], ids["韻律教室"])


def test_已停課場次不佔用時段_不構成衝突(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    a = make(om, ids)
    b = make(om, ids, name="飛輪", coach_id=ids["c02"], classroom_id=ids["小教室"], seat_limit=5)
    add_session(engine, a["id"], ids["c01"], ids["韻律教室"], FUTURE)
    add_session(engine, b["id"], ids["c02"], ids["小教室"], FUTURE, status="cancelled")
    assert om.patch(f"{URL}/{a['id']}", json={"coach_id": ids["c02"]}).status_code == 200


def test_下架與上架_不動場次(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    c = make(om, ids)
    sid = add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE)
    res = om.patch(f"{URL}/{c['id']}", json={"status": "inactive"})
    assert res.status_code == 200 and res.json()["status"] == "inactive"
    assert session_row(engine, sid) == (ids["c01"], ids["韻律教室"], "open")
    assert om.get(URL).json()[0]["status"] == "inactive"  # 清單仍含下架
    assert om.patch(f"{URL}/{c['id']}", json={"status": "active"}).json()["status"] == "active"


def test_清單依id排序_PATCH後反映新值(env):
    app, _, ids = env
    om = client(app, "ops_manager")
    a, b = make(om, ids), make(om, ids, name="B")
    om.patch(f"{URL}/{a['id']}", json={"price": 777})
    rows = om.get(URL).json()
    assert [r["id"] for r in rows] == [a["id"], b["id"]] and rows[0]["price"] == 777


@pytest.mark.parametrize("who", ["front_desk", "coach", "sys_admin", "member"])
def test_無權者403_訪客401_不回資料(env, who):
    app, _, ids = env
    make(client(app, "ops_manager"), ids)
    c = client(app, who)
    for res in (c.get(URL), c.post(URL, json=body(ids)), c.patch(f"{URL}/1", json={"price": 1}), c.patch(f"{URL}/abc", json={})):
        assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN" and "瑜珈入門" not in res.text
    g = client(app, "guest")
    for res in (g.get(URL), g.post(URL, json=body(ids)), g.patch(f"{URL}/1", json={"price": 1})):
        assert res.status_code == 401


def test_資料庫約束_兩條EXCLUDE與CHECK(env):
    app, engine, ids = env
    c = make(client(app, "ops_manager"), ids)
    add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE)
    with pytest.raises(IntegrityError):  # 同教室同時段
        add_session(engine, c["id"], ids["c02"], ids["韻律教室"], FUTURE)
    with pytest.raises(IntegrityError):  # 同教練同時段
        add_session(engine, c["id"], ids["c01"], ids["小教室"], FUTURE)
    add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE, status="cancelled")  # 停課不佔用
    with pytest.raises(IntegrityError):  # end_at 須晚於 start_at
        add_session(engine, c["id"], ids["c02"], ids["小教室"], FUTURE, hours=0)
    add_session(engine, c["id"], ids["c01"], ids["韻律教室"], FUTURE + " + interval '1 hour'")  # 首尾相接（[) 區間）不衝突
    for stmt in (
        "UPDATE course SET seat_limit = 0",
        "UPDATE course SET price = 0",
        "UPDATE course SET status = 'x'",
        "UPDATE course_session SET status = 'x'",
        # session_date 須等於 start_at 的台北日期
        "UPDATE course_session SET session_date = session_date + 1",
    ):
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(text(stmt))


def test_教練下拉只含啟用中教練(env):
    app, _, ids = env
    res = client(app, "ops_manager").get("/api/v1/coaches")
    assert res.status_code == 200
    assert res.json() == [{"id": ids["coach"], "name": "coach"}, {"id": ids["c01"], "name": "教練一"}, {"id": ids["c02"], "name": "教練二"}]


@pytest.mark.parametrize("who", ["front_desk", "coach", "sys_admin", "member"])
def test_教練下拉無權者403_訪客401(env, who):
    app, _, _ = env
    res = client(app, who).get("/api/v1/coaches")
    assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN"
    assert client(app, "guest").get("/api/v1/coaches").status_code == 401
