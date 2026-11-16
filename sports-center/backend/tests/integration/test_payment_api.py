"""Story 3.2：POST /payments、GET /payments/preview（冪等、失敗、本人檢查）。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.modules.payments.source import Prepared, register_source, unregister_source
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"


class FakeSource:
    """target 即 source_id；target 1、2 屬於會員甲，3 屬於會員乙。"""

    def __init__(self, owners):
        self.owners, self.applied = owners, 0

    def prepare(self, uow, payer, target):
        return Prepared(self.owners[target], 500, f"測試項目{target}")

    def apply_paid(self, uow, payer, target, method):
        self.applied += 1
        return target

    def lock_for_refund(self, uow, source_id):
        return self.owners[source_id]

    def apply_refunded(self, uow, source_id, amount):
        pass

    def refund_preview(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不試算退款")

    def request_refund(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不申請退費")


class Env:
    def __init__(self, a, b, src, engine):
        self.a, self.b, self.src, self.engine = a, b, src, engine


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for n, e in (("甲", "a@x.com"), ("乙", "b@x.com")):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                {"n": n, "e": e, "h": h},
            )
        ids = [r[0] for r in c.execute(text("SELECT id FROM member ORDER BY id"))]
    src = FakeSource({1: ids[0], 2: ids[0], 3: ids[1]})
    register_source("reservation", src)
    app = create_app(Settings(app_env="test", database_url=test_database_url))

    def login(email):
        c = TestClient(app)
        assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
        return c

    try:
        yield Env(login("a@x.com"), login("b@x.com"), src, migrated_engine)
    finally:
        unregister_source("reservation")
        truncate_business_tables(migrated_engine)


def _body(target=1, outcome="success", source_type="reservation"):
    return {"source_type": source_type, "target": target, "outcome": outcome}


def _post(client, key="K1", **kw):
    headers = {} if key is None else {"Idempotency-Key": key}
    return client.post("/api/v1/payments", json=_body(**kw), headers=headers)


def _rows(env):
    with env.engine.connect() as c:
        return c.execute(text("SELECT id, request_hash, idempotency_key FROM payment ORDER BY id")).all()


def test_preview_本人_200無寫入(env):
    r = env.a.get("/api/v1/payments/preview", params={"source_type": "reservation", "target": 1})
    assert r.status_code == 200
    assert r.json() == {"source_type": "reservation", "item_name": "測試項目1", "amount": 500}
    assert not _rows(env) and env.src.applied == 0


def test_preview_他人404_未註冊來源404(env):
    r = env.a.get("/api/v1/payments/preview", params={"source_type": "reservation", "target": 3})
    assert r.status_code == 404
    r = env.a.get("/api/v1/payments/preview", params={"source_type": "enrollment", "target": 1})
    assert r.status_code == 404


def test_付款成功_寫一列含_request_hash(env):
    r = _post(env.a)
    assert r.status_code == 200
    body = r.json()
    assert (body["result"], body["amount"], body["item_name"]) == ("paid", 500, "測試項目1")
    (row,) = _rows(env)
    assert body["payment_id"] == row[0] and len(row[1]) == 64


def test_同key同內容重送_同一筆(env):
    first = _post(env.a).json()
    again = _post(env.a)
    assert again.status_code == 200 and again.json() == first
    assert len(_rows(env)) == 1 and env.src.applied == 1


def test_同key不同內容_409_REUSED(env):
    _post(env.a)
    r = _post(env.a, target=2)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(_rows(env)) == 1


def test_新key對已付來源_409_ALREADY_PAID(env):
    _post(env.a)
    r = _post(env.a, key="K2")
    assert r.status_code == 409 and r.json()["error"]["code"] == "ALREADY_PAID"
    assert len(_rows(env)) == 1


def test_付款失敗_不寫列_且不佔key(env):
    r = _post(env.a, outcome="failure")
    assert r.status_code == 200
    assert r.json() == {"result": "failed", "payment_id": None, "amount": 500, "item_name": "測試項目1"}
    assert not _rows(env) and env.src.applied == 0
    assert _post(env.a).json()["result"] == "paid"  # 同一個 key 之後仍可成功
    assert len(_rows(env)) == 1


def test_他人來源付款_404(env):
    assert _post(env.a, target=3).status_code == 404
    assert _post(env.a, target=3, outcome="failure").status_code == 404
    assert not _rows(env)


def test_不同會員可用相同key(env):
    assert _post(env.a, target=1).status_code == 200
    assert _post(env.b, target=3).status_code == 200
    assert len(_rows(env)) == 2


def test_key_缺少_400_REQUIRED(env):
    r = _post(env.a, key=None)
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


@pytest.mark.parametrize("key", ["   ", "x" * 101])
def test_key_空白或過長_400_VALIDATION(env, key):
    r = _post(env.a, key=key)
    err = r.json()["error"]
    assert r.status_code == 400 and err["code"] == "VALIDATION_ERROR"
    assert err["details"]["fields"][0]["field"] == "Idempotency-Key"
    assert "xxx" not in r.text  # 不回輸入值


def test_key_前後空白會去除(env):
    first = _post(env.a, key="  K1  ").json()
    assert _post(env.a, key="K1").json() == first
    assert len(_rows(env)) == 1


def test_key_剛好100字元可用(env):
    assert _post(env.a, key="x" * 100).status_code == 200


@pytest.mark.parametrize("bad", [{"target": 0}, {"target": "a"}, {"outcome": "maybe"}, {"source_type": "bogus"}])
def test_本文格式錯誤_400(env, bad):
    r = env.a.post("/api/v1/payments", json={**_body(), **bad}, headers={"Idempotency-Key": "K1"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_訪客401(env):
    c = TestClient(env.a.app)
    assert c.post("/api/v1/payments", json=_body(), headers={"Idempotency-Key": "K"}).status_code == 401
    assert c.get("/api/v1/payments/preview", params={"source_type": "reservation", "target": 1}).status_code == 401


def _first_lookup_misses(monkeypatch):
    """模擬並發：第一次查 key 時對方尚未提交（查無），INSERT 時才撞唯一索引。"""
    from app.modules.payments import service

    real, calls = service._find_replay, []

    def fake(*a, **kw):
        calls.append(1)
        return None if len(calls) == 1 else real(*a, **kw)

    monkeypatch.setattr(service, "_find_replay", fake)


def test_並發同key_同內容_撞索引後回放同一筆(env, monkeypatch):
    first = _post(env.a).json()
    _first_lookup_misses(monkeypatch)
    again = _post(env.a)
    assert again.status_code == 200 and again.json() == first
    assert len(_rows(env)) == 1


def test_並發同key_不同內容_撞索引後409_REUSED(env, monkeypatch):
    _post(env.a)
    _first_lookup_misses(monkeypatch)
    r = _post(env.a, target=2)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(_rows(env)) == 1


def test_回放時來源prepare丟錯_項目名稱留空_金額取自帳本(env, monkeypatch):
    from app.platform.errors import DomainError

    first = _post(env.a).json()

    def boom(*a, **kw):
        raise DomainError("NOT_FOUND")

    monkeypatch.setattr(env.src, "prepare", boom)
    again = _post(env.a)
    assert again.status_code == 200
    assert again.json() == {**first, "item_name": ""}


def test_target超過int64_400而非500(env):
    big = 2**63
    assert _post(env.a, target=big).status_code == 400
    r = env.a.get("/api/v1/payments/preview", params={"source_type": "reservation", "target": big})
    assert r.status_code == 400
