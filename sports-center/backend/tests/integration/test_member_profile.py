"""Story 2.3：GET／PATCH /members/me。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/members/me"
PW = "Abc12345"


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for name, email in [("甲", "a@x.com"), ("乙", "b@x.com")]:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                {"n": name, "e": email, "h": h},
            )
        c.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd',:h)"), {"h": h}
        )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def member_client(app, email="a@x.com"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def row(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM member WHERE email=:e"), {"e": email}).mappings().first()


def test_讀取自己的資料(env):
    app, _ = env
    res = member_client(app).get(URL)
    assert res.status_code == 200
    out = res.json()
    assert out["name"] == "甲" and out["birth_date"] == "2000-01-02" and out["phone"] == "0911111111"
    assert out["email"] == "a@x.com" and out["category"] == "general" and out["member_no"].startswith("M")
    assert "password_hash" not in out


def test_本人限定_兩位會員各讀各的(env):
    app, _ = env
    assert member_client(app, "b@x.com").get(URL).json()["name"] == "乙"
    assert member_client(app, "a@x.com").get(URL).json()["name"] == "甲"


def test_未登入_401_員工_403(env):
    app, _ = env
    for method in ("get", "patch"):
        res = getattr(TestClient(app), method)(URL, **({"json": {"phone": "0922222222"}} if method == "patch" else {}))
        assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHENTICATED"
    staff = TestClient(app)
    assert staff.post("/api/v1/auth/staff/login", json={"username": "fd", "password": PW}).status_code == 200
    assert staff.get(URL).status_code == 403
    assert staff.patch(URL, json={"phone": "0922222222"}).status_code == 403


def test_修改電話與Email成功且持久化(env):
    app, engine = env
    res = member_client(app).patch(URL, json={"phone": " 0922222222 ", "email": "  New@X.com "})
    assert res.status_code == 200
    assert res.json()["email"] == "new@x.com" and res.json()["phone"] == "0922222222"
    r = row(engine, "new@x.com")
    assert r["phone"] == "0922222222" and r["name"] == "甲"
    assert row(engine, "a@x.com") is None


def test_只改電話_Email不變(env):
    app, engine = env
    res = member_client(app).patch(URL, json={"phone": "0933333333"})
    assert res.status_code == 200 and res.json()["email"] == "a@x.com"
    assert row(engine, "a@x.com")["phone"] == "0933333333"


def test_Email被他人使用_409_原值不變(env):
    app, engine = env
    c = member_client(app)
    for email in ("b@x.com", "B@X.com"):
        res = c.patch(URL, json={"phone": "0944444444", "email": email})
        assert res.status_code == 409 and res.json()["error"]["code"] == "EMAIL_TAKEN"
    r = row(engine, "a@x.com")
    assert r["phone"] == "0911111111"  # 同一請求的電話也一併回滾


def test_改成自己目前的Email不算重複(env):
    app, _ = env
    assert member_client(app).patch(URL, json={"email": "A@x.com"}).status_code == 200


@pytest.mark.parametrize(
    "extra",
    [{"name": "改名"}, {"birth_date": "1999-01-01"}, {"birthday": "1999-01-01"}, {"name": "改名", "phone": "0955555555"},
     {"name": "x", "phone": "bad"}],
)
def test_不可改欄位_422_全部不變(env, extra):
    app, engine = env
    res = member_client(app).patch(URL, json=extra)
    assert res.status_code == 422 and res.json()["error"]["code"] == "FIELD_NOT_EDITABLE"
    r = row(engine, "a@x.com")
    assert r["name"] == "甲" and str(r["birth_date"]) == "2000-01-02" and r["phone"] == "0911111111"


@pytest.mark.parametrize("payload", [{}, {"phone": "abc12345"}, {"email": "not-an-email"}, {"phone": "1234567"}])
def test_空本文或格式錯_400(env, payload):
    app, engine = env
    res = member_client(app).patch(URL, json=payload)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "not-an-email" not in res.text
    assert row(engine, "a@x.com")["phone"] == "0911111111"
