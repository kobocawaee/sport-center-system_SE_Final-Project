"""Story 4.1：並行修改場地開閉館不破壞約束。"""
import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency
URL = "/api/v1/venues"
PW = "Abc12345"
BODY = {"name": "羽球場A", "venue_type": "羽球場", "usage_mode": "reservation", "capacity": 4,
        "open_time": "08:00", "close_time": "11:00", "status": "open"}


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    with migrated_engine.begin() as c:
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('a','sys_admin','0900000000','sys_admin',:h)"),
                  {"h": hash_password(PW)})
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def admin_client(app):
    c = TestClient(app)
    assert c.post("/api/v1/auth/staff/login", json={"username": "sys_admin", "password": PW}).status_code == 200
    return c


def test_並行修改開閉館不會破壞約束(env):
    """兩個請求各改一邊：合併後只有一個合法。鎖定後重驗，不會出現 500 或 open>=close。"""
    app, engine = env
    admin_a, admin_b = admin_client(app), admin_client(app)
    v = admin_a.post(URL, json=BODY).json()
    results = []

    def go(c, body):
        results.append(c.patch(f"{URL}/{v['id']}", json=body).status_code)

    ts = [threading.Thread(target=go, args=(admin_a, {"close_time": "09:00"})),
          threading.Thread(target=go, args=(admin_b, {"open_time": "10:00"}))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == [200, 400]
    with engine.connect() as conn:
        row = conn.execute(text("SELECT open_time, close_time FROM venue")).one()
    assert row.open_time < row.close_time
