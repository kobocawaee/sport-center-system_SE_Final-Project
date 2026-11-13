"""Story 2.3：兩位會員同時把 Email 改成同一個，唯一約束保證恰一人成功。"""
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
URL = "/api/v1/members/me"
PW = "Abc12345"


def test_並行改成同一Email恰一人成功(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    try:
        app = create_app(Settings(app_env="test", database_url=test_database_url))
        h = hash_password(PW)
        with migrated_engine.begin() as c:
            for name, email in [("甲", "a@x.com"), ("乙", "b@x.com")]:
                c.execute(
                    text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                    {"n": name, "e": email, "h": h},
                )
        clients = []
        for email in ("a@x.com", "b@x.com"):
            client = TestClient(app)
            assert client.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
            clients.append(client)

        barrier = Barrier(len(clients))

        def patch(client: TestClient) -> int:
            barrier.wait()  # 兩個請求同時出發，才真的競爭唯一約束
            return client.patch(URL, json={"email": "same@x.com"}).status_code

        with ThreadPoolExecutor(len(clients)) as pool:
            codes = sorted(pool.map(patch, clients))
        assert codes == [200, 409]
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM member WHERE email='same@x.com'")).scalar() == 1
    finally:
        truncate_business_tables(migrated_engine)
