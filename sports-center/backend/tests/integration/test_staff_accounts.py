"""Story 2.4：員工帳號管理（POST／GET／PATCH /staff）。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/staff"
PW = "Abc12345"


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for username, role in [("admin1", "sys_admin"), ("admin2", "sys_admin"), ("fd", "front_desk"),
                               ("coach", "coach"), ("ops", "ops_manager")]:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,:r,'0900000000',:u,:h)"),
                {"u": username, "r": role, "h": h},
            )
        c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"),
            {"h": h},
        )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def staff_client(app, username="admin1"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/staff/login", json={"username": username, "password": PW}).status_code == 200
    return c


def staff_id(engine, username):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM staff WHERE username=:u"), {"u": username}).scalar_one()


def staff_row(engine, username):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM staff WHERE username=:u"), {"u": username}).mappings().first()


NEW = {"name": "新員工", "role": "front_desk", "phone": "0912345678", "username": "fd01", "password": "Abc12345"}


def test_新增員工成功且可登入(env):
    app, engine = env
    res = staff_client(app).post(URL, json=NEW)
    assert res.status_code == 201
    out = res.json()
    assert out["username"] == "fd01" and out["role"] == "front_desk" and out["status"] == "active"
    assert "password" not in out and "password_hash" not in out
    assert out["created_at"].endswith("+08:00")
    assert staff_row(engine, "fd01")["password_changed_at"] is None
    login = TestClient(app).post("/api/v1/auth/staff/login", json={"username": "fd01", "password": "Abc12345"})
    assert login.status_code == 200 and login.json()["role"] == "front_desk"


def test_帳號首尾空白被去除(env):
    app, engine = env
    assert staff_client(app).post(URL, json={**NEW, "username": " fd01 "}).json()["username"] == "fd01"
    assert staff_row(engine, "fd01") is not None


def test_帳號重複_409(env):
    app, engine = env
    c = staff_client(app)
    assert c.post(URL, json=NEW).status_code == 201
    res = c.post(URL, json=NEW)
    assert res.status_code == 409 and res.json()["error"]["code"] == "USERNAME_TAKEN"
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM staff WHERE username='fd01'")).scalar() == 1


@pytest.mark.parametrize(
    "patch",
    [{"role": "waiter"}, {"username": ""}, {"username": "a b"}, {"username": "a" * 51}, {"name": ""}, {"phone": "abc"}],
)
def test_新增欄位不合_400(env, patch):
    app, engine = env
    res = staff_client(app).post(URL, json={**NEW, **patch})
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert staff_row(engine, "fd01") is None


@pytest.mark.parametrize("pw", ["abcdefgh", "12345678", "Ab1", "A1" + "x" * 127])
def test_弱密碼或超長_422(env, pw):
    app, engine = env
    res = staff_client(app).post(URL, json={**NEW, "password": pw})
    assert res.status_code == 422 and res.json()["error"]["code"] == "WEAK_PASSWORD"
    assert staff_row(engine, "fd01") is None


def test_查詢含停用者且不含密碼(env):
    app, engine = env
    c = staff_client(app)
    with engine.begin() as conn:
        conn.execute(text("UPDATE staff SET status='disabled' WHERE username='ops'"))
    res = c.get(URL)
    assert res.status_code == 200
    rows = res.json()
    assert [r["username"] for r in rows] == ["admin1", "admin2", "fd", "coach", "ops"]
    assert rows[-1]["status"] == "disabled"
    assert all("password_hash" not in r for r in rows)


def test_修改姓名電話角色並持久化(env):
    app, engine = env
    res = staff_client(app).patch(f"{URL}/{staff_id(engine, 'fd')}", json={"name": "新名", "phone": "0987654321", "role": "coach"})
    assert res.status_code == 200 and res.json()["role"] == "coach"
    row = staff_row(engine, "fd")
    assert (row["name"], row["phone"], row["role"]) == ("新名", "0987654321", "coach")


@pytest.mark.parametrize("body", [{"password": "Newpass99"}, {"name": "x", "password": "Newpass99"}, {}, {"username": "z"}, {"role": None}])
def test_PATCH不接受密碼未知欄位或空本文(env, body):
    app, engine = env
    before = staff_row(engine, "fd")
    res = staff_client(app).patch(f"{URL}/{staff_id(engine, 'fd')}", json=body)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    after = staff_row(engine, "fd")
    assert after["password_hash"] == before["password_hash"]
    assert after["password_changed_at"] is None and after["name"] == before["name"]


def test_PATCH不存在的id_404(env):
    app, _ = env
    res = staff_client(app).patch(f"{URL}/99999", json={"name": "x"})
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"


def test_停用後舊cookie立即401且無法登入且列仍在(env):
    app, engine = env
    fd = staff_client(app, "fd")
    assert fd.get("/api/v1/auth/me").status_code == 200
    res = staff_client(app).patch(f"{URL}/{staff_id(engine, 'fd')}", json={"status": "disabled"})
    assert res.status_code == 200 and res.json()["status"] == "disabled"
    assert fd.get("/api/v1/auth/me").status_code == 401
    login = TestClient(app).post("/api/v1/auth/staff/login", json={"username": "fd", "password": PW})
    assert login.status_code == 403 and login.json()["error"]["code"] == "ACCOUNT_DISABLED"
    assert staff_row(engine, "fd")["status"] == "disabled"
    assert staff_client(app).delete(f"{URL}/{staff_id(engine, 'fd')}").status_code == 405  # 沒有刪除端點


def test_改角色立即生效(env):
    app, engine = env
    fd = staff_client(app, "fd")
    assert "register_member" in fd.get("/api/v1/auth/me").json()["permissions"]
    assert staff_client(app).patch(f"{URL}/{staff_id(engine, 'fd')}", json={"role": "sys_admin"}).status_code == 200
    me = fd.get("/api/v1/auth/me").json()
    assert me["role"] == "sys_admin" and "register_member" not in me["permissions"]
    assert fd.get(URL).status_code == 200  # 新角色立即取得 manage_staff


def test_只剩一位admin時停用或降級_422(env):
    app, engine = env
    c = staff_client(app)
    admin2 = staff_id(engine, "admin2")
    assert c.patch(f"{URL}/{admin2}", json={"status": "disabled"}).status_code == 200  # 兩位時可停用其一
    admin1 = staff_id(engine, "admin1")
    for body in ({"status": "disabled"}, {"role": "coach"}, {"role": "coach", "status": "disabled"}):
        res = c.patch(f"{URL}/{admin1}", json=body)
        assert res.status_code == 422 and res.json()["error"]["code"] == "LAST_ADMIN"
    row = staff_row(engine, "admin1")
    assert (row["role"], row["status"]) == ("sys_admin", "active")
    assert c.patch(f"{URL}/{admin1}", json={"name": "改名"}).status_code == 200  # 不減少 admin 的修改仍可


def test_停用的admin不算數(env):
    app, engine = env
    c = staff_client(app)
    assert c.patch(f"{URL}/{staff_id(engine, 'admin2')}", json={"status": "disabled"}).status_code == 200
    # 啟用另一位 admin 之後，才可停用 admin1
    assert c.patch(f"{URL}/{staff_id(engine, 'fd')}", json={"role": "sys_admin"}).status_code == 200
    assert c.patch(f"{URL}/{staff_id(engine, 'admin1')}", json={"status": "disabled"}).status_code == 200


@pytest.mark.parametrize("username", ["fd", "coach", "ops"])
def test_其他員工角色_403且不回資料(env, username):
    app, engine = env
    c = staff_client(app, username)
    assert c.get(URL).status_code == 403
    res = c.post(URL, json=NEW)
    assert res.status_code == 403 and "fd01" not in res.text
    assert c.patch(f"{URL}/{staff_id(engine, 'fd')}", json={"name": "x"}).status_code == 403
    assert staff_row(engine, "fd01") is None


def test_會員403_訪客401(env):
    app, engine = env
    member = TestClient(app)
    assert member.post("/api/v1/auth/member/login", json={"email": "m@x.com", "password": PW}).status_code == 200
    guest = TestClient(app)
    for client, code in ((member, 403), (guest, 401)):
        assert client.get(URL).status_code == code
        assert client.post(URL, json=NEW).status_code == code
        assert client.patch(f"{URL}/1", json={"name": "x"}).status_code == code
    assert staff_row(engine, "fd01") is None


def test_停用後重新啟用_停用前的舊cookie不復活(env):
    app, engine = env
    fd = staff_client(app, "fd")
    admin = staff_client(app)
    sid = staff_id(engine, "fd")
    assert admin.patch(f"{URL}/{sid}", json={"status": "disabled"}).status_code == 200
    assert admin.patch(f"{URL}/{sid}", json={"status": "active"}).status_code == 200
    assert fd.get("/api/v1/auth/me").status_code == 401  # 舊 cookie 仍失效
    assert staff_client(app, "fd").get("/api/v1/auth/me").status_code == 200  # 重新登入可用
    assert staff_row(engine, "fd")["password_hash"] is not None


def test_PATCH_id超出範圍_400而非500(env):
    app, _ = env
    c = staff_client(app)
    for bad in ("0", str(2**63), "abc"):
        res = c.patch(f"{URL}/{bad}", json={"name": "x"})
        assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_帳號轉小寫_Admin與admin視為同一帳號(env):
    app, engine = env
    c = staff_client(app)
    res = c.post(URL, json={**NEW, "username": "  FD01 "})
    assert res.status_code == 201 and res.json()["username"] == "fd01"
    assert staff_row(engine, "fd01") is not None
    again = c.post(URL, json={**NEW, "username": "fD01"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "USERNAME_TAKEN"
    # 與既有的 admin1 以大小寫不同的寫法重複
    assert c.post(URL, json={**NEW, "username": "ADMIN1"}).status_code == 409


def test_員工登入不分帳號大小寫(env):
    app, _ = env
    for typed in ("ADMIN1", " Admin1 "):
        res = TestClient(app).post("/api/v1/auth/staff/login", json={"username": typed, "password": PW})
        assert res.status_code == 200 and res.json()["role"] == "sys_admin"


def test_員工登入帳號格式不合_仍是401(env):
    app, _ = env
    res = TestClient(app).post("/api/v1/auth/staff/login", json={"username": "a b", "password": PW})
    assert res.status_code == 401 and res.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_停用其他admin後只剩一位_重新啟用後可再降級(env):
    """停用 admin2 → 只剩 admin1，再次降級 admin1 為 LAST_ADMIN；重新啟用 admin2 後即可降級 admin1。"""
    app, engine = env
    c = staff_client(app)
    assert c.patch(f"{URL}/{staff_id(engine, 'admin2')}", json={"status": "disabled"}).status_code == 200
    last = c.patch(f"{URL}/{staff_id(engine, 'admin1')}", json={"role": "coach"})
    assert last.status_code == 422 and last.json()["error"]["code"] == "LAST_ADMIN"
    assert c.patch(f"{URL}/{staff_id(engine, 'admin2')}", json={"status": "active"}).status_code == 200
    assert c.patch(f"{URL}/{staff_id(engine, 'admin1')}", json={"role": "coach"}).status_code == 200
