"""Story 2.5：代註冊、會員查詢、修改、重設密碼、find_member_by_no_or_qr。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.modules.identity.public import find_member_by_no_or_qr
from app.platform.auth import hash_password, verify_password
from app.platform.password_policy import validate_password
from app.platform.settings import Settings
from app.platform.uow import open_uow
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/members"
PW = "Abc12345"
NEW = {"name": "周美華", "birth_date": "1985-03-04", "phone": "0922333444", "email": "new@x.com"}


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for username, role in [("fd", "front_desk"), ("coach", "coach"), ("ops", "ops_manager"), ("admin", "sys_admin")]:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,:r,'0900000000',:u,:h)"),
                {"u": username, "r": role, "h": h},
            )
        c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES "
                 "('王小明','1990-05-01','0912345678','m1@x.com',:h),('李大華','1991-06-02','0987-654-321','m2@x.com',:h)"),
            {"h": h},
        )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def staff_client(app, username="fd"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/staff/login", json={"username": username, "password": PW}).status_code == 200
    return c


def member_client(app, email="m1@x.com", password=PW):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": password}).status_code == 200
    return c


def member_id(engine, email="m1@x.com"):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM member WHERE email=:e"), {"e": email}).scalar_one()


def member_row(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM member WHERE email=:e"), {"e": email}).mappings().first()


# ---------- POST /members：三種呼叫者 ----------

def test_訪客自註冊行為不變_密碼自填且回應無初始密碼(env):
    app, engine = env
    res = TestClient(app).post(URL, json={**NEW, "password": "Mine12345"})
    assert res.status_code == 201
    assert "initial_password" not in res.json() and "password" not in res.json()
    assert verify_password("Mine12345", member_row(engine, "new@x.com")["password_hash"])


def test_沒送密碼又沒登入_401_不建立(env):
    # 註冊頁一定會送密碼，所以沒送密碼只可能是登入已過期的工作人員 → UNAUTHENTICATED，前端據此登出
    app, engine = env
    res = TestClient(app).post(URL, json=NEW)
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHENTICATED"
    assert member_row(engine, "new@x.com") is None


def test_過期的工作人員cookie代註冊_401(env):
    app, engine = env
    c = TestClient(app)
    c.cookies.set("session", "garbage.token")
    res = c.post(URL, json=NEW)
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHENTICATED"
    assert member_row(engine, "new@x.com") is None


def test_訪客自註冊弱密碼仍_422(env):
    app, _ = env
    res = TestClient(app).post(URL, json={**NEW, "password": "abcdefgh"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "WEAK_PASSWORD"


def test_偽造cookie視同訪客(env):
    app, _ = env
    c = TestClient(app)
    c.cookies.set("session", "garbage.token")
    assert c.post(URL, json={**NEW, "password": PW}).status_code == 201


def test_工作人員代註冊_產生合格初始密碼且只存雜湊(env):
    app, engine = env
    c = staff_client(app)
    res = c.post(URL, json={**NEW, "email": " New@X.com "})
    assert res.status_code == 201
    out = res.json()
    assert res.headers["cache-control"] == "no-store"
    assert out["email"] == "new@x.com" and out["category"] == "general" and out["member_no"].startswith("M")
    initial = out["initial_password"]
    validate_password(initial)
    row = member_row(engine, "new@x.com")
    assert row["password_hash"].startswith("$argon2") and verify_password(initial, row["password_hash"])
    assert initial not in str(dict(row))
    # 初始密碼可登入；之後的查詢不再出現
    login = TestClient(app).post("/api/v1/auth/member/login", json={"email": "new@x.com", "password": initial})
    assert login.status_code == 200
    assert "initial_password" not in c.get(URL, params={"q": out["member_no"]}).text


def test_代註冊不可指定密碼_400(env):
    app, engine = env
    res = staff_client(app).post(URL, json={**NEW, "password": PW})
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert member_row(engine, "new@x.com") is None


def test_代註冊Email重複_409含大小寫(env):
    app, engine = env
    res = staff_client(app).post(URL, json={**NEW, "email": "M1@X.com"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "EMAIL_TAKEN"
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM member")).scalar() == 2


def test_代註冊欄位缺漏_400(env):
    app, _ = env
    res = staff_client(app).post(URL, json={"name": "x"})
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_已登入會員呼叫_403不建立(env):
    app, engine = env
    res = member_client(app).post(URL, json={**NEW, "password": PW})
    assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN"
    assert member_row(engine, "new@x.com") is None


@pytest.mark.parametrize("username", ["coach", "ops", "admin"])
def test_非工作人員員工呼叫代註冊_403(env, username):
    app, engine = env
    res = staff_client(app, username).post(URL, json=NEW)
    assert res.status_code == 403
    assert member_row(engine, "new@x.com") is None


# ---------- GET /members?q= ----------

@pytest.mark.parametrize("q", ["{NO}", "{no}", " {NO} ", "王小", "0912345678", "0912"])
def test_查詢三種方式都找到且含基本資料與身分別(env, q):
    app, engine = env
    no = member_row(engine, "m1@x.com")["member_no"]  # sequence 不隨 TRUNCATE 重置，編號取自 DB
    res = staff_client(app).get(URL, params={"q": q.replace("{NO}", no).replace("{no}", no.lower())})
    assert res.status_code == 200
    rows = res.json()
    assert [r["name"] for r in rows] == ["王小明"]
    assert rows[0]["member_no"] == no and rows[0]["category"] == "general"
    assert rows[0]["birth_date"] == "1990-05-01" and rows[0]["phone"] == "0912345678"
    assert "password_hash" not in rows[0]


def test_電話含連字號可用有無連字號查到(env):
    app, _ = env
    c = staff_client(app)
    assert [r["name"] for r in c.get(URL, params={"q": "0987654321"}).json()] == ["李大華"]
    assert [r["name"] for r in c.get(URL, params={"q": "0987-654"}).json()] == ["李大華"]


def test_查無結果回空陣列(env):
    app, _ = env
    assert staff_client(app).get(URL, params={"q": "不存在"}).json() == []


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "   "}, {"q": "x" * 51}, {"q": "a\x00b"}])
def test_q必填且不可空白_400(env, params):
    app, _ = env
    res = staff_client(app).get(URL, params=params)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_LIKE萬用字元當一般字元(env):
    app, _ = env
    c = staff_client(app)
    assert c.get(URL, params={"q": "%"}).json() == []
    assert c.get(URL, params={"q": "_"}).json() == []


def test_LIKE跳脫_名字含萬用字元的會員查得到且不誤中他人(env):
    app, engine = env
    with engine.begin() as c:
        for name, email in [("100%達標", "p@x.com"), ("a_b", "u@x.com"), ("axb", "x@x.com"), ("c\\d", "b@x.com")]:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-01','0911111111',:e,'x')"),
                {"n": name, "e": email},
            )
    c = staff_client(app)
    names = lambda q: [r["name"] for r in c.get(URL, params={"q": q}).json()]  # noqa: E731
    assert names("100%") == ["100%達標"]
    assert names("a_b") == ["a_b"]  # `_` 不是萬用字元，不會中 axb
    assert names("c\\d") == ["c\\d"]
    assert names("%") == ["100%達標"]  # `%` 只比對含字面 % 的名字，不是全部


def test_結果最多20筆依id排序(env):
    app, engine = env
    with engine.begin() as c:
        for i in range(25):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-01','0911111111',:e,'x')"),
                {"n": f"批量{i:02d}", "e": f"bulk{i}@x.com"},
            )
    rows = staff_client(app).get(URL, params={"q": "批量"}).json()
    assert len(rows) == 20
    assert [r["name"] for r in rows] == [f"批量{i:02d}" for i in range(20)]


# ---------- PATCH /members/{id} ----------

def test_修改姓名生日電話並持久化_Email與密碼不變(env):
    app, engine = env
    before = member_row(engine, "m1@x.com")
    res = staff_client(app).patch(f"{URL}/{before['id']}", json={"name": "王大明", "birth_date": "1992-02-03", "phone": "0999888777"})
    assert res.status_code == 200
    row = member_row(engine, "m1@x.com")
    assert (row["name"], str(row["birth_date"]), row["phone"]) == ("王大明", "1992-02-03", "0999888777")
    assert row["email"] == "m1@x.com" and row["password_hash"] == before["password_hash"] and row["password_changed_at"] is None


@pytest.mark.parametrize(
    "body",
    [{"email": "z@x.com"}, {"password": "Newpass99"}, {"name": "x", "email": "z@x.com"}, {"category": "senior"}, {}, {"name": None}, {"phone": "abc"}],
)
def test_PATCH只允許姓名生日電話_其餘400不變更(env, body):
    app, engine = env
    before = member_row(engine, "m1@x.com")
    res = staff_client(app).patch(f"{URL}/{before['id']}", json=body)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert dict(member_row(engine, "m1@x.com")) == dict(before)


def test_PATCH不存在_404且超大id_400(env):
    app, _ = env
    c = staff_client(app)
    res = c.patch(f"{URL}/99999", json={"name": "x"})
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"
    assert c.patch(f"{URL}/{2**63}", json={"name": "x"}).status_code == 400


def test_me路徑不被member_id蓋過(env):
    app, _ = env
    assert member_client(app).get(f"{URL}/me").status_code == 200
    assert member_client(app).patch(f"{URL}/me", json={"phone": "0911222333"}).status_code == 200


# ---------- POST /members/{id}/reset-password ----------

def test_重設密碼_新初始密碼可登入_舊密碼失效(env):
    app, engine = env
    res = staff_client(app).post(f"{URL}/{member_id(engine)}/reset-password")
    assert res.status_code == 200 and res.headers["cache-control"] == "no-store"
    initial = res.json()["initial_password"]
    validate_password(initial)
    row = member_row(engine, "m1@x.com")
    assert verify_password(initial, row["password_hash"]) and row["password_changed_at"] is not None

    def login(pw):
        return TestClient(app).post("/api/v1/auth/member/login", json={"email": "m1@x.com", "password": pw}).status_code

    assert login(PW) == 401 and login(initial) == 200


def test_重設前簽發的cookie在重設後失效(env):
    app, engine = env
    old = member_client(app)
    assert old.get(f"{URL}/me").status_code == 200
    initial = staff_client(app).post(f"{URL}/{member_id(engine)}/reset-password").json()["initial_password"]
    assert old.get(f"{URL}/me").status_code == 401
    assert old.get("/api/v1/auth/me").status_code == 401
    # 以新密碼重新登入的 session 有效
    assert member_client(app, password=initial).get(f"{URL}/me").status_code == 200


def test_重設密碼不存在_404(env):
    app, _ = env
    res = staff_client(app).post(f"{URL}/99999/reset-password")
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_以初始密碼登入的會員可自行改密碼(env):
    app, _ = env
    initial = staff_client(app).post(URL, json=NEW).json()["initial_password"]
    c = member_client(app, "new@x.com", initial)
    assert c.post("/api/v1/auth/change-password", json={"old_password": initial, "new_password": "Brand9876"}).status_code == 204


# ---------- 權限 ----------

def test_GET_PATCH_reset對非工作人員一律拒絕且不變更(env):
    app, engine = env
    mid = member_id(engine)
    before = dict(member_row(engine, "m1@x.com"))
    callers = [("訪客", TestClient(app), 401), ("會員", member_client(app), 403)]
    callers += [(u, staff_client(app, u), 403) for u in ("coach", "ops", "admin")]
    for who, c, status in callers:
        for res in (
            c.get(URL, params={"q": "王小明"}),
            c.patch(f"{URL}/{mid}", json={"name": "駭客"}),
            c.post(f"{URL}/{mid}/reset-password"),
        ):
            assert res.status_code == status, who
            assert "member_no" not in res.text and "initial_password" not in res.text, who
    assert dict(member_row(engine, "m1@x.com")) == before


def test_會員路由表沒有刪除或停用會員的端點(env):
    app, _ = env
    for route in app.routes:
        path = getattr(route, "path", "")
        if path.startswith("/api/v1/members"):
            assert not (set(route.methods) & {"DELETE", "PUT"}), path
            assert "disable" not in path and "delete" not in path and "deactivate" not in path, path


# ---------- find_member_by_no_or_qr ----------

def test_find_member_by_no_or_qr(env):
    app, engine = env
    with open_uow(engine, app.state.clock) as uow:
        no = member_row(engine, "m1@x.com")["member_no"]
        found = find_member_by_no_or_qr(uow, no)
        assert found["name"] == "王小明" and found["member_no"] == no and "password_hash" not in found
        assert find_member_by_no_or_qr(uow, f" {no.lower()} ")["id"] == found["id"]
        assert find_member_by_no_or_qr(uow, "M999999") is None
        assert find_member_by_no_or_qr(uow, "王小明") is None
        assert find_member_by_no_or_qr(uow, "M0000\x001") is None  # 含 NUL 不應拋例外
