"""Story 10.4：正式連線池設定下，超過連線池容量的已登入請求同時送出，不得互相等待到逾時。

負載測試發現：身分檢查與登入用 yield 依賴的 Session，連線要到回應結束才釋放，業務端 open_uow 再借一條，
每個請求同時佔 2 條；30 個並發就把連線池（5＋10）佔滿、30 秒後全部 500。
既有並行測試都把連線池調到 100 以上，所以沒有測到；本測試刻意**不覆寫** app.state.engine，用 make_engine 的正式設定。
"""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform import db
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"
N = db.POOL_SIZE + db.MAX_OVERFLOW + 10  # 超過連線池總容量（60）
LIMIT_SECONDS = 20  # 修正前會等到連線池逾時（30 秒）才 500


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    assert app.state.engine.pool.size() == db.POOL_SIZE and app.state.engine.pool._max_overflow == db.MAX_OVERFLOW  # 正式設定
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for i in range(N):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) "
                     "VALUES (:n,'2000-01-02',:p,:e,:h,'general')"),
                {"n": f"m{i}", "p": f"09{i:08d}", "e": f"m{i}@x.com", "h": h},
            )
    yield app
    app.state.engine.dispose()
    truncate_business_tables(migrated_engine)


def _burst(fn):
    """N 個執行緒各用自己的用戶端，barrier 同步起跑；回傳 (狀態碼清單, 耗時)。"""
    barrier = Barrier(N)

    def one(i):
        return fn(i, barrier)

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=N) as pool:
        results = list(pool.map(one, range(N)))
    return results, time.perf_counter() - t0


def test_超過連線池容量的已登入請求同時送出_全部成功且不逾時(env):
    clients = []
    for i in range(N):
        c = TestClient(env)
        assert c.post("/api/v1/auth/member/login", json={"email": f"m{i}@x.com", "password": PW}).status_code == 200
        clients.append(c)

    def fn(i, barrier):
        barrier.wait()
        return clients[i].get("/api/v1/reservations/me").status_code  # 身分檢查＋open_uow

    codes, secs = _burst(fn)
    assert codes == [200] * N, codes
    assert secs < LIMIT_SECONDS, secs


def test_超過連線池容量的登入請求同時送出_全部成功且不逾時(env):
    def fn(i, barrier):
        c = TestClient(env)
        barrier.wait()
        return c.post("/api/v1/auth/member/login", json={"email": f"m{i}@x.com", "password": PW}).status_code

    codes, _ = _burst(fn)
    # 不斷言耗時：60 個 argon2 驗證同時搶 CPU，耗時隨機器忙碌程度浮動（曾達 30 秒）；
    # 連線池死鎖的症狀是逾時後回 500，由狀態碼判定即可。
    assert codes == [200] * N, codes
