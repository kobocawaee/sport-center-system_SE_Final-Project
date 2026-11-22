"""Story 2.4：LAST_ADMIN 並行防護與帳號並行新增。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency
URL = "/api/v1/staff"
PW = "Abc12345"


def _setup(migrated_engine, test_database_url, admins=("a1", "a2")):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for u in admins:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,'sys_admin','0900000000',:u,:h)"),
                {"u": u, "h": h},
            )
    clients = {}
    for u in admins:
        client = TestClient(app)
        assert client.post("/api/v1/auth/staff/login", json={"username": u, "password": PW}).status_code == 200
        clients[u] = client
    return app, clients


def _ids(engine):
    with engine.connect() as c:
        return {r.username: r.id for r in c.execute(text("SELECT id, username FROM staff"))}


def _race(calls):
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait()  # 同時出發，才真的競爭
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def _active_admins(engine) -> int:
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM staff WHERE role='sys_admin' AND status='active'")).scalar()


@pytest.mark.parametrize("body", [{"status": "disabled"}, {"role": "coach"}])
def test_兩位admin同時對停用或降級對方_恰一個成功(migrated_engine, test_database_url, body):
    try:
        _, clients = _setup(migrated_engine, test_database_url)
        ids = _ids(migrated_engine)
        results = _race([
            lambda: clients["a1"].patch(f"{URL}/{ids['a2']}", json=body),
            lambda: clients["a2"].patch(f"{URL}/{ids['a1']}", json=body),
        ])
        winners = [r for r in results if r.status_code == 200]
        losers = [r for r in results if r.status_code != 200]
        assert len(winners) == 1, [r.status_code for r in results]
        # 輸的一方：若對方先停用／降級自己，身分檢查就會回 401／403；
        # 若通過身分檢查才輸在最後一位管理員檢查，則為 422 LAST_ADMIN。
        loser = losers[0]
        assert loser.status_code in (401, 403, 422), loser.status_code
        if loser.status_code == 422:
            assert loser.json()["error"]["code"] == "LAST_ADMIN"
        assert _active_admins(migrated_engine) == 1
    finally:
        truncate_business_tables(migrated_engine)


def test_三位admin同時互相停用_至少留一位(migrated_engine, test_database_url):
    try:
        _, clients = _setup(migrated_engine, test_database_url, admins=("a1", "a2", "a3"))
        ids = _ids(migrated_engine)
        results = _race([
            lambda: clients["a1"].patch(f"{URL}/{ids['a2']}", json={"status": "disabled"}),
            lambda: clients["a2"].patch(f"{URL}/{ids['a3']}", json={"status": "disabled"}),
            lambda: clients["a3"].patch(f"{URL}/{ids['a1']}", json={"status": "disabled"}),
        ])
        # 兩位成功、一位失敗。失敗的一位：若在通過身分檢查前就已被別人停用則為 401；
        # 通過身分檢查才輸在最後一位管理員檢查則為 422 LAST_ADMIN（兩者視請求先後而定，與兩位 admin 的測試同一判準）。
        codes = sorted(r.status_code for r in results)
        assert codes in ([200, 200, 401], [200, 200, 422]), codes
        for r in results:
            if r.status_code == 422:
                assert r.json()["error"]["code"] == "LAST_ADMIN"
        assert _active_admins(migrated_engine) == 1
    finally:
        truncate_business_tables(migrated_engine)


def test_並行新增同一帳號_恰一筆成功(migrated_engine, test_database_url):
    try:
        _, clients = _setup(migrated_engine, test_database_url)
        body = {"name": "新", "role": "coach", "phone": "0912345678", "username": "dup", "password": PW}
        results = _race([lambda: clients["a1"].post(URL, json=body), lambda: clients["a2"].post(URL, json=body)])
        assert sorted(r.status_code for r in results) == [201, 409]
        assert next(r for r in results if r.status_code == 409).json()["error"]["code"] == "USERNAME_TAKEN"
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM staff WHERE username='dup'")).scalar() == 1
    finally:
        truncate_business_tables(migrated_engine)


def test_升級與停用同時發生_啟用中admin不會歸零(migrated_engine, test_database_url):
    """coach 被升為 sys_admin 的同時被停用，且兩位原有 admin 互相停用：不得 500，最後至少一位啟用中 admin。"""
    for _ in range(5):  # 競態不一定每次都撞上，多跑幾輪
        try:
            _, clients = _setup(migrated_engine, test_database_url)
            with migrated_engine.begin() as c:
                c.execute(text(
                    "INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('c','coach','0900000000','c1',:h)"
                ), {"h": hash_password(PW)})
            ids = _ids(migrated_engine)
            results = _race([
                lambda: clients["a1"].patch(f"{URL}/{ids['c1']}", json={"role": "sys_admin"}),
                lambda: clients["a2"].patch(f"{URL}/{ids['c1']}", json={"status": "disabled"}),
                lambda: clients["a1"].patch(f"{URL}/{ids['a2']}", json={"status": "disabled"}),
                lambda: clients["a2"].patch(f"{URL}/{ids['a1']}", json={"status": "disabled"}),
            ])
            assert all(r.status_code in (200, 401, 422) for r in results), [r.status_code for r in results]
            assert _active_admins(migrated_engine) >= 1
        finally:
            truncate_business_tables(migrated_engine)
