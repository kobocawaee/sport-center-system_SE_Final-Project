import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import Principal, hash_password
from app.platform.errors import DomainError
from app.platform.ownership import ensure_self
from app.platform.permissions import require
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"


@pytest.fixture
def env(migrated_engine, test_database_url):
    """會真的 commit 的資料（API 另開連線），結束後清表。"""
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    r = APIRouter()

    @r.get("/t/venue")
    def venue(_: Principal = Depends(require("manage_venue"))):
        return {"ok": True}

    @r.get("/t/members/{member_id}")
    def member_view(member_id: int, p: Principal = Depends(require("edit_profile"))):
        ensure_self(p, member_id)
        return {"id": member_id}

    app.include_router(r)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for name, role in [("fd", "front_desk"), ("om", "ops_manager"), ("sa", "sys_admin")]:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:n,:r,'0',:n,:h)"),
                {"n": name, "r": role, "h": h},
            )
        c.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash,status) "
                 "VALUES ('old','coach','0','old',:h,'disabled')"),
            {"h": h},
        )
        for e in ("a@x.com", "b@x.com"):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) "
                     "VALUES (:e,'2000-01-01','0',:e,:h)"),
                {"e": e, "h": h},
            )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def _login(app, kind, ident):
    c = TestClient(app)
    body = {"email": ident, "password": PW} if kind == "member" else {"username": ident, "password": PW}
    res = c.post(f"/api/v1/auth/{kind}/login", json=body)
    assert res.status_code == 200, res.text
    return c, res


def test_permission_matrix_route(env):
    app, _ = env
    guest = TestClient(app).get("/t/venue")
    assert guest.status_code == 401 and guest.json()["error"]["code"] == "UNAUTHENTICATED"
    for kind, ident in [("member", "a@x.com"), ("staff", "fd"), ("staff", "om")]:
        c, _r = _login(app, kind, ident)
        res = c.get("/t/venue")
        assert res.status_code == 403
        assert res.json() == {"error": {"code": "FORBIDDEN", "message": "沒有權限執行此操作", "details": {}}}
    c, _r = _login(app, "staff", "sa")
    assert c.get("/t/venue").status_code == 200


def test_disabled_staff_invalidated_immediately(env):
    app, engine = env
    c, _r = _login(app, "staff", "sa")
    assert c.get("/api/v1/auth/me").status_code == 200
    with engine.begin() as conn:
        conn.execute(text("UPDATE staff SET status='disabled' WHERE username='sa'"))
    assert c.get("/api/v1/auth/me").status_code == 401


def test_deleted_account_token_rejected(env):
    app, engine = env
    c, _r = _login(app, "member", "b@x.com")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM member WHERE email='b@x.com'"))
    assert c.get("/api/v1/auth/me").status_code == 401


def test_tampered_cookie_rejected(env):
    app, _ = env
    c, _r = _login(app, "staff", "sa")
    c.cookies.set("session", "abc.def")
    assert c.get("/api/v1/auth/me").status_code == 401


def test_self_check_returns_404_for_other_member(env):
    app, engine = env
    with engine.connect() as conn:
        ids = dict(conn.execute(text("SELECT email, id FROM member")).all())
    c, _r = _login(app, "member", "a@x.com")
    assert c.get(f"/t/members/{ids['a@x.com']}").status_code == 200
    res = c.get(f"/t/members/{ids['b@x.com']}")
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"
    with pytest.raises(DomainError):
        ensure_self(Principal("staff", ids["a@x.com"], "sys_admin"), ids["a@x.com"])


def test_login_cookie_flags_and_me(env):
    app, _ = env
    c, res = _login(app, "staff", "sa")
    cookie = res.headers["set-cookie"]
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    me = c.get("/api/v1/auth/me").json()
    assert me["role"] == "sys_admin" and "manage_venue" in me["permissions"]
    assert "secure" not in cookie.lower()
    out = c.post("/api/v1/auth/logout")
    assert out.status_code == 204 and "session=" in out.headers["set-cookie"]
    assert c.get("/api/v1/auth/me").status_code == 401


def test_member_me_shape_and_production_secure_cookie(env, test_database_url):
    app, _ = env
    c, _r = _login(app, "member", "a@x.com")
    me = c.get("/api/v1/auth/me").json()
    assert me["kind"] == "member" and me["role"] is None
    assert "reserve" in me["permissions"] and "manage_venue" not in me["permissions"]
    prod = create_app(Settings(app_env="production", secret_key="x", database_url=test_database_url))
    res = TestClient(prod).post("/api/v1/auth/staff/login", json={"username": "sa", "password": PW})
    assert res.status_code == 200 and "secure" in res.headers["set-cookie"].lower()


def test_production_without_secret_cookie_request_is_401_not_500(env, test_database_url):
    prod = create_app(Settings(app_env="production", database_url=test_database_url))
    c = TestClient(prod)
    c.cookies.set("session", "abc.def")
    assert c.get("/api/v1/auth/me").status_code == 401


def test_oversized_password_rejected(env):
    app, _ = env
    res = TestClient(app).post("/api/v1/auth/staff/login", json={"username": "sa", "password": "x" * 1000})
    assert res.status_code == 400


def test_login_failures_identical(env):
    app, _ = env
    bodies = []
    for body in [
        {"username": "nobody", "password": PW},
        {"username": "sa", "password": "wrong"},
        {"username": "old", "password": PW},
    ]:
        res = TestClient(app).post("/api/v1/auth/staff/login", json=body)
        assert res.status_code == 401 and "set-cookie" not in res.headers
        bodies.append(res.json())
    assert bodies[0] == bodies[1] == bodies[2]
    assert bodies[0]["error"]["code"] == "INVALID_CREDENTIALS"
    res = TestClient(app).post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": "bad"})
    assert res.json() == bodies[0]


def test_member_no_generated_and_unique(env):
    _, engine = env
    with engine.connect() as conn:
        nos = [r[0] for r in conn.execute(text("SELECT member_no FROM member ORDER BY id"))]
    assert len(nos) == 2 and len(set(nos)) == 2
    assert all(n[0] == "M" and len(n) == 7 for n in nos)
