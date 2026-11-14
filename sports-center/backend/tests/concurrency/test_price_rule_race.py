"""Story 4.3：並行新增同一條價格規則，只有一個成功，其餘 409。"""
import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency
PW = "Abc12345"


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    with migrated_engine.begin() as c:
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('o','ops_manager','0900000000','ops_manager',:h)"),
                  {"h": hash_password(PW)})
        c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                       "VALUES ('羽球場A','羽球場','reservation',4,'08:00','22:00','open',now())"))
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def test_並行新增相同價格規則只一筆成功(env):
    app, engine = env
    clients = []
    for _ in range(8):
        c = TestClient(app)
        assert c.post("/api/v1/auth/staff/login", json={"username": "ops_manager", "password": PW}).status_code == 200
        clients.append(c)
    with engine.connect() as conn:
        vid = conn.execute(text("SELECT id FROM venue")).scalar_one()
    body = {"venue_id": vid, "time_type": "weekday", "price": 200, "effective_date": "2026-12-01"}
    results, barrier = [], threading.Barrier(len(clients))

    def go(c):
        barrier.wait()
        results.append(c.post("/api/v1/price-rules", json=body).status_code)

    ts = [threading.Thread(target=go, args=(c,)) for c in clients]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == [201] + [409] * 7
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM price_rule")).scalar_one() == 1
