from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.modules.payments.source import Prepared, register_source, unregister_source
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency
PW = "Abc12345"


class FakeSource:
    def __init__(self, member_id):
        self.member_id = member_id

    def prepare(self, uow, payer, target):
        return Prepared(self.member_id, 500, "測試項目")

    def apply_paid(self, uow, payer, target, method):
        return target

    def lock_for_refund(self, uow, source_id):
        return self.member_id

    def apply_refunded(self, uow, source_id, amount):
        pass

    def refund_preview(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不試算退款")

    def request_refund(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不申請退費")


@pytest.fixture
def client(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    with migrated_engine.begin() as c:
        mid = c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com',:h) RETURNING id"),
            {"h": hash_password(PW)},
        ).scalar_one()
    register_source("reservation", FakeSource(mid))
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": PW}).status_code == 200
    try:
        yield c
    finally:
        unregister_source("reservation")
        truncate_business_tables(migrated_engine)


def _race(client, keys):
    barrier = Barrier(len(keys))

    def go(key):
        barrier.wait()
        return client.post(
            "/api/v1/payments",
            json={"source_type": "reservation", "target": 1, "outcome": "success"},
            headers={"Idempotency-Key": key},
        )

    with ThreadPoolExecutor(len(keys)) as pool:
        return list(pool.map(go, keys))


def _count(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM payment")).scalar()


def test_同來源不同key_恰一成功_另一ALREADY_PAID(client, migrated_engine):
    res = _race(client, ["A", "B", "C", "D"])
    assert sorted(r.status_code for r in res) == [200, 409, 409, 409]
    assert all(r.json()["error"]["code"] == "ALREADY_PAID" for r in res if r.status_code == 409)
    assert _count(migrated_engine) == 1


def test_同來源同key_全部回放同一筆(client, migrated_engine):
    res = _race(client, ["A"] * 4)
    assert [r.status_code for r in res] == [200] * 4
    assert len({r.json()["payment_id"] for r in res}) == 1
    assert _count(migrated_engine) == 1
