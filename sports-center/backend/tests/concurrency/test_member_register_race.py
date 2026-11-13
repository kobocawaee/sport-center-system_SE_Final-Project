from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency


def test_同一_Email_同時註冊恰一個成功(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    try:
        client = TestClient(create_app(Settings(app_env="test", database_url=test_database_url)))
        n = 6
        barrier = Barrier(n)

        def register(i: int) -> int:
            barrier.wait()
            # 大小寫混用，確認正規化後仍落在同一個唯一鍵
            email = "Race@X.com" if i % 2 else "race@x.com"
            return client.post(
                "/api/v1/members",
                json={"name": f"同名{i}", "birth_date": "1990-05-01", "phone": "0912345678",
                      "email": email, "password": "Abc12345"},
            ).status_code

        with ThreadPoolExecutor(n) as pool:
            codes = sorted(pool.map(register, range(n)))
        assert codes == [201] + [409] * (n - 1)
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM member")).scalar() == 1
    finally:
        truncate_business_tables(migrated_engine)
