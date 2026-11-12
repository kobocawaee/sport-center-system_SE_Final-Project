"""Story 2.2：登入 Email 正規化、停用員工、改密碼與舊 token 失效、登入限速、日誌不含密碼與 token。"""
import io
import json
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.logging import JsonFormatter
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"
NEW_PW = "Newpass99"
T0 = datetime(2026, 11, 12, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    clock = FixedClock(T0)
    app.state.clock = clock
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) "
                       "VALUES ('m','2000-01-01','0','a@x.com',:h)"), {"h": h})
        for name, status in [("sa", "active"), ("old", "disabled")]:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash,status) "
                           "VALUES (:n,'sys_admin','0',:n,:h,:s)"), {"n": name, "h": h, "s": status})
    yield app, clock, migrated_engine
    truncate_business_tables(migrated_engine)


def _member(app, email="a@x.com", pw=PW):
    c = TestClient(app)
    return c, c.post("/api/v1/auth/member/login", json={"email": email, "password": pw})


def _staff(app, username="sa", pw=PW):
    c = TestClient(app)
    return c, c.post("/api/v1/auth/staff/login", json={"username": username, "password": pw})


# ---- Email 正規化、停用員工 ----

def test_member_login_email_is_trimmed_and_case_insensitive(env):
    app, _, _ = env
    c, res = _member(app, "  A@X.com ")
    assert res.status_code == 200 and res.json()["kind"] == "member"
    assert c.get("/api/v1/auth/me").status_code == 200


def test_disabled_staff_403_only_with_correct_password(env):
    app, _, _ = env
    _, res = _staff(app, "old")
    assert res.status_code == 403 and res.json()["error"]["code"] == "ACCOUNT_DISABLED"
    assert "set-cookie" not in res.headers
    _, bad = _staff(app, "old", "wrong")
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_cross_endpoint_login_rejected(env):
    app, _, _ = env
    assert _member(app, "sa")[1].status_code == 401
    c = TestClient(app)
    res = c.post("/api/v1/auth/staff/login", json={"username": "a@x.com", "password": PW})
    assert res.status_code == 401 and res.json()["error"]["code"] == "INVALID_CREDENTIALS"


# ---- 改密碼 ----

@pytest.mark.parametrize("login,account", [(_member, "a@x.com"), (_staff, "sa")])
def test_change_password_revokes_old_tokens_keeps_current_session(env, login, account):
    app, clock, _ = env
    other, _r = login(app, account)  # 另一個裝置
    cur, _r = login(app, account)
    clock.advance(timedelta(minutes=5))
    res = cur.post("/api/v1/auth/change-password", json={"old_password": PW, "new_password": NEW_PW})
    assert res.status_code == 204 and "session=" in res.headers["set-cookie"]
    assert cur.get("/api/v1/auth/me").status_code == 200  # 本次 session 換發新 token
    assert other.get("/api/v1/auth/me").status_code == 401  # 舊 token 失效
    assert login(app, account, NEW_PW)[1].status_code == 200
    assert login(app, account, PW)[1].status_code == 401


def test_change_password_wrong_old_or_weak_new_keeps_password(env):
    app, _, _ = env
    c, _r = _member(app)
    wrong = c.post("/api/v1/auth/change-password", json={"old_password": "nope", "new_password": NEW_PW})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "WRONG_OLD_PASSWORD"
    for weak in ["short1A", "12345678", "abcdefgh", "A1" + "x" * 127]:
        res = c.post("/api/v1/auth/change-password", json={"old_password": PW, "new_password": weak})
        assert res.status_code == 422 and res.json()["error"]["code"] == "WEAK_PASSWORD"
        assert weak not in res.text
    assert _member(app)[1].status_code == 200  # 密碼不變
    assert c.get("/api/v1/auth/me").status_code == 200  # 失敗不使 token 失效


def test_change_password_requires_login(env):
    app, _, _ = env
    res = TestClient(app).post("/api/v1/auth/change-password", json={"old_password": PW, "new_password": NEW_PW})
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHENTICATED"


# ---- 限速 ----

def _fail(app, n, email="a@x.com"):
    return [_member(app, email, "wrong")[1] for _ in range(n)]


def test_lock_after_five_failures_then_expires(env):
    app, clock, engine = env
    res = _fail(app, 5)
    assert [r.status_code for r in res] == [401] * 5  # 第 5 次仍回 401
    locked = _member(app, "a@x.com", PW)[1]  # 鎖定中連正確密碼也拒絕
    assert locked.status_code == 429 and "set-cookie" not in locked.headers
    body = locked.json()["error"]
    assert body["code"] == "TOO_MANY_ATTEMPTS" and body["details"] == {"retry_after_minutes": 15}
    assert locked.headers["Retry-After"] == "900"
    clock.advance(timedelta(minutes=14, seconds=1))
    again = _member(app, "a@x.com", PW)[1]
    assert again.status_code == 429 and again.json()["error"]["details"] == {"retry_after_minutes": 1}
    assert again.headers["Retry-After"] == "59"
    clock.advance(timedelta(seconds=59))
    assert _member(app, "a@x.com", PW)[1].status_code == 200
    with engine.connect() as c:  # 成功登入後清除
        assert c.execute(text("SELECT count(*) FROM login_throttle")).scalar() == 0


def test_locked_attempts_do_not_extend_lock(env):
    app, clock, _ = env
    _fail(app, 5)
    clock.advance(timedelta(minutes=10))
    assert _member(app, "a@x.com", "wrong")[1].status_code == 429
    clock.advance(timedelta(minutes=5))  # 距第 5 次失敗滿 15 分鐘
    assert _member(app, "a@x.com", PW)[1].status_code == 200


def test_success_resets_counter_and_window_expiry_restarts_count(env):
    app, clock, _ = env
    _fail(app, 4)
    assert _member(app)[1].status_code == 200  # 成功重置
    _fail(app, 4)
    assert _member(app)[1].status_code == 200  # 仍未鎖
    _fail(app, 4)
    clock.advance(timedelta(minutes=16))  # 超過視窗，計數重新開始
    _fail(app, 4)
    assert _member(app)[1].status_code == 200


def test_throttle_counts_unknown_accounts_and_normalizes_email(env):
    app, _, _ = env
    assert [r.status_code for r in _fail(app, 5, "ghost@x.com")] == [401] * 5
    assert _member(app, "ghost@x.com")[1].status_code == 429  # 不存在的帳號同樣鎖定
    for e in ["A@x.com", " a@X.COM", "a@x.com", "A@X.com", "a@x.com"]:
        _member(app, e, "wrong")  # 大小寫與空白視為同一帳號
    assert _member(app, "a@x.com", PW)[1].status_code == 429


def test_throttle_is_per_kind_and_account_and_disabled_not_counted(env):
    app, _, _ = env
    _fail(app, 5)
    assert _staff(app, "sa")[1].status_code == 200  # 員工與會員分開計
    for _ in range(6):
        assert _staff(app, "old")[1].status_code == 403  # 停用員工正確密碼不算失敗
    assert [_staff(app, "sa", "wrong")[1].status_code for _ in range(5)] == [401] * 5
    assert _staff(app, "sa")[1].status_code == 429


# ---- 日誌 ----

def test_logs_contain_no_password_or_token(env):
    app, _, _ = env
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonFormatter())
    app_logger = logging.getLogger("app")
    app_logger.addHandler(handler)
    try:
        _member(app, "a@x.com", "Wrongpass1")
        c, ok = _member(app)
        token = c.cookies.get("session")
        c.post("/api/v1/auth/change-password", json={"old_password": PW, "new_password": NEW_PW})
        c.post("/api/v1/auth/change-password", json={"old_password": "Wrongold9", "new_password": "Secret777"})
    finally:
        app_logger.removeHandler(handler)
    out = buf.getvalue()
    assert "/api/v1/auth/member/login" in out and "change-password" in out
    for secret in [PW, NEW_PW, "Wrongpass1", "Wrongold9", "Secret777", token]:
        assert secret and secret not in out
    json.loads(out.splitlines()[0])
