"""Story 2.6：同一會員同時送出兩筆申請，partial unique 保證恰一筆成功，且不留孤兒檔。"""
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
PW = "Abc12345"


def test_並行兩筆申請恰一筆成功(migrated_engine, test_database_url, tmp_path):
    truncate_business_tables(migrated_engine)
    try:
        app = create_app(Settings(app_env="test", database_url=test_database_url, storage_root=tmp_path))
        with migrated_engine.begin() as c:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com',:h)"),
                {"h": hash_password(PW)},
            )
        clients = []
        for _ in range(2):
            client = TestClient(app)
            assert client.post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": PW}).status_code == 200
            clients.append(client)
        barrier = Barrier(2)

        def post(client: TestClient) -> int:
            barrier.wait()
            return client.post(
                "/api/v1/category-applications",
                data={"category": "senior"},
                files={"file": ("a.pdf", b"%PDF-1.4 hello", "application/pdf")},
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            codes = sorted(pool.map(post, clients))
        assert codes == [201, 409]
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM category_application")).scalar() == 1
        assert len(list((tmp_path / "certificates").iterdir())) == 1
    finally:
        truncate_business_tables(migrated_engine)
