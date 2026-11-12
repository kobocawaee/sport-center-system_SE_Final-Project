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


def test_同一_Email_同時代註冊恰一個成功(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    try:
        with migrated_engine.begin() as c:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('fd','front_desk','0900000000','fd',:h)"),
                {"h": hash_password("Abc12345")},
            )
        app = create_app(Settings(app_env="test", database_url=test_database_url))
        n = 6
        barrier = Barrier(n)
        clients = []
        for _ in range(n):
            c = TestClient(app)
            assert c.post("/api/v1/auth/staff/login", json={"username": "fd", "password": "Abc12345"}).status_code == 200
            clients.append(c)

        def register(i: int) -> int:
            barrier.wait()
            email = "Race@X.com" if i % 2 else "race@x.com"
            return clients[i].post(
                "/api/v1/members",
                json={"name": f"同名{i}", "birth_date": "1990-05-01", "phone": "0912345678", "email": email},
            ).status_code

        with ThreadPoolExecutor(n) as pool:
            codes = sorted(pool.map(register, range(n)))
        assert codes == [201] + [409] * (n - 1)
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM member")).scalar() == 1
    finally:
        truncate_business_tables(migrated_engine)
