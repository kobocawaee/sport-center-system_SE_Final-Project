"""Story 3.3：GET /payments（依身分分流、篩選、台北日期邊界、分頁、唯讀）。

付款列直接 INSERT（沒有真實付款來源）；時間欄位由測試指定。
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"
TPE = ZoneInfo("Asia/Taipei")


def _at(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=TPE)


class Env:
    pass


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    h = hash_password(PW)
    e = Env()
    e.engine = migrated_engine
    with migrated_engine.begin() as c:
        for n, em in (("甲", "a@x.com"), ("乙", "b@x.com")):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                {"n": n, "e": em, "h": h},
            )
        e.a, e.b = c.execute(text("SELECT id FROM member ORDER BY id")).scalars().all()
        e.a_no, e.b_no = c.execute(text("SELECT member_no FROM member ORDER BY id")).scalars().all()
        for r, u, n in (("front_desk", "fd", "雅婷"), ("ops_manager", "om", "主管"), ("coach", "co", "教練"), ("sys_admin", "sa", "管理員")):
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:n,:r,'0987000009',:u,:h)"),
                {"n": n, "r": r, "u": u, "h": h},
            )
        e.fd_id = c.execute(text("SELECT id FROM staff WHERE username='fd'")).scalar_one()
    e.app = create_app(Settings(app_env="test", database_url=test_database_url))

    def login(path, body):
        c = TestClient(e.app)
        assert c.post(path, json=body).status_code == 200
        return c

    e.ma = login("/api/v1/auth/member/login", {"email": "a@x.com", "password": PW})
    e.mb = login("/api/v1/auth/member/login", {"email": "b@x.com", "password": PW})
    for k, u in (("fd", "fd"), ("om", "om"), ("co", "co"), ("sa", "sa")):
        setattr(e, k, login("/api/v1/auth/staff/login", {"username": u, "password": PW}))
    e.guest = TestClient(e.app)
    yield e
    truncate_business_tables(migrated_engine)


_seq = iter(range(1, 10_000))


def add(env, member_id, at, source_type="reservation", type_="payment", method="online_sim", staff_id=None, amount=500):
    n = next(_seq)
    with env.engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,staff_id,idempotency_key,created_at) "
                "VALUES (:m,:st,:sid,:a,:t,:me,:s,:k,:at)"
            ),
            {"m": member_id, "st": source_type, "sid": n, "a": amount, "t": type_, "me": method, "s": staff_id,
             "k": f"k{n}" if type_ == "payment" else None, "at": at},
        )
    return n


def _count(env):
    with env.engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM payment")).scalar_one()


@pytest.fixture
def seeded(env):
    add(env, env.a, _at("2026-11-03T10:00:00"))
    add(env, env.a, _at("2026-11-04T10:00:00"), source_type="member_ticket")
    add(env, env.b, _at("2026-11-05T10:00:00"), method="counter", staff_id=env.fd_id)
    return env


def _get(client, **params):
    return client.get("/api/v1/payments", params=params)


def test_會員只看到本人的紀錄(seeded):
    r = _get(seeded.ma)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2 and len(body["items"]) == 2
    assert {i["member_no"] for i in body["items"]} == {seeded.a_no}
    assert [i["created_at"][:10] for i in body["items"]] == ["2026-11-04", "2026-11-03"]  # 新到舊


def test_會員指定他人編號_403且不回資料(seeded):
    r = _get(seeded.ma, member=seeded.b_no)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"
    assert "items" not in r.json() and seeded.b_no not in r.text


def test_會員指定不存在的編號_同樣403(seeded):
    assert _get(seeded.ma, member="M999999").status_code == 403


def test_會員指定自己的編號_視為本人(seeded):
    r = _get(seeded.ma, member=seeded.a_no)
    assert r.status_code == 200 and r.json()["total"] == 2


def test_會員的其他篩選只作用於本人(seeded):
    r = _get(seeded.ma, source_type="member_ticket")
    assert r.json()["total"] == 1
    assert _get(seeded.mb, source_type="member_ticket").json()["total"] == 0


@pytest.mark.parametrize("who", ["fd", "om"])
def test_員工不帶篩選回全部_含經手員工(seeded, who):
    r = _get(getattr(seeded, who))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3
    keys = {"id", "created_at", "member_no", "member_name", "source_type", "source_id", "type", "method", "amount", "staff_name"}
    assert all(set(i) == keys for i in body["items"])
    newest = body["items"][0]
    assert newest["member_name"] == "乙" and newest["method"] == "counter" and newest["staff_name"] == "雅婷"
    assert all(i["staff_name"] is None for i in body["items"][1:])


def test_教練與系統管理員_403_訪客_401(seeded):
    for who in ("co", "sa"):
        r = _get(getattr(seeded, who))
        assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN" and "items" not in r.json()
    r = _get(seeded.guest)
    assert r.status_code == 401 and "items" not in r.json()


@pytest.mark.parametrize("params", [{"member": "xyz"}, {"limit": 0}, {"offset": -1}, {"date_from": "abc"}, {"source_type": "x"}])
def test_無權者帶格式錯誤的參數_一律403_訪客401(seeded, params):
    for who in ("co", "sa"):
        r = _get(getattr(seeded, who), **params)
        assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    assert _get(seeded.guest, **params).status_code == 401
    assert _get(seeded.fd, **params).status_code == 400  # 有權者仍是 400


def test_員工以會員編號篩選(seeded):
    assert _get(seeded.fd, member=seeded.b_no).json()["total"] == 1
    assert _get(seeded.fd, member="M999999").json() == {"items": [], "total": 0, "limit": 50, "offset": 0}


def test_會員編號格式錯誤_400(seeded):
    r = _get(seeded.fd, member="abc")
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_日期邊界以台北日期為界_23_59_59與00_00_00(env):
    add(env, env.a, _at("2026-11-04T23:59:59"), source_type="member_ticket")
    add(env, env.a, _at("2026-11-05T00:00:00"), source_type="member_ticket")
    r = _get(env.fd, source_type="member_ticket", date_from="2026-11-05", date_to="2026-11-05")
    items = r.json()["items"]
    assert [i["created_at"] for i in items] == ["2026-11-05T00:00:00+08:00"]


def test_日期含當天_迄日23_59_59納入_次日00_00_00不納入(env):
    add(env, env.a, _at("2026-11-05T23:59:59"))
    add(env, env.a, _at("2026-11-06T00:00:00"))
    assert _get(env.fd, date_to="2026-11-05").json()["total"] == 1
    assert _get(env.fd, date_to="2026-11-04").json()["total"] == 0
    assert _get(env.fd, date_from="2026-11-06").json()["total"] == 1
    assert _get(env.fd, date_from="2026-11-05", date_to="2026-11-06").json()["total"] == 2


def test_起日晚於迄日_400(seeded):
    r = _get(seeded.fd, date_from="2026-11-06", date_to="2026-11-05")
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "params",
    [{"date_to": "9999-12-31"}, {"date_from": "9999-12-31"}, {"date_from": "0001-01-01"}, {"date_to": "1999-12-31"}, {"date_from": "2101-01-01"}],
)
def test_日期超出合理範圍_400_不回500(seeded, params):
    r = _get(seeded.fd, **params)
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "9999" not in r.text and "0001" not in r.text  # 錯誤訊息不含使用者輸入值


def test_日期範圍邊界值可用(seeded):
    assert _get(seeded.fd, date_from="2000-01-01", date_to="2100-12-31").json()["total"] == 3


def test_篩選組合取交集(seeded):
    r = _get(seeded.fd, member=seeded.a_no, source_type="member_ticket", date_from="2026-11-04", date_to="2026-11-04")
    assert r.json()["total"] == 1
    assert _get(seeded.fd, member=seeded.b_no, source_type="member_ticket").json()["total"] == 0


def test_退款列如實回傳(env):
    add(env, env.a, _at("2026-11-05T10:00:00"), type_="refund", method="counter", staff_id=env.fd_id, amount=200)
    i = _get(env.fd).json()["items"][0]
    assert i["type"] == "refund" and i["amount"] == 200 and i["staff_name"] == "雅婷"


def test_分頁與上限(env):
    for d in range(120):
        add(env, env.a, _at("2026-10-01T00:00:00").replace(minute=d // 60, second=d % 60))
    body = _get(env.fd, limit=50, offset=100).json()
    assert body["total"] == 120 and len(body["items"]) == 20 and body["limit"] == 50 and body["offset"] == 100
    assert len(_get(env.fd).json()["items"]) == 50  # 預設 50
    for bad in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert _get(env.fd, **bad).status_code == 400
    ids = [i["id"] for i in _get(env.fd, limit=100).json()["items"]]
    assert len(ids) == len(set(ids)) == 100


def test_查詢不改動付款列(seeded):
    before = _count(seeded)
    for c in (seeded.ma, seeded.fd, seeded.om):
        _get(c)
        _get(c, member=seeded.b_no)
    assert _count(seeded) == before


def test_路由只有GET與POST_沒有修改或刪除端點(env):
    methods = {
        (path, m.upper())
        for path, ops in env.app.openapi()["paths"].items()
        if path.startswith("/api/v1/payments")
        for m in ops
    }
    assert methods == {
        ("/api/v1/payments", "GET"),
        ("/api/v1/payments", "POST"),
        ("/api/v1/payments/preview", "GET"),
        ("/api/v1/payments/refund-preview", "GET"),  # Story 6.2：唯讀試算，不寫入資料
        ("/api/v1/payments/refund", "POST"),  # Story 6.3：票券退費，退款列為新增、不修改付款列
    }
    # 對付款紀錄嘗試修改／刪除一律不被支援
    for m in ("put", "patch", "delete"):
        assert getattr(env.fd, m)("/api/v1/payments").status_code == 405
        assert getattr(env.fd, m)("/api/v1/payments/1").status_code in (404, 405)
