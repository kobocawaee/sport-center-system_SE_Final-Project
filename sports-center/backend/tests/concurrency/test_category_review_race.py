"""Story 2.7：兩位工作人員同時審核同一筆，只有一個成功，另一個 409 ALREADY_REVIEWED；會員身分別與審核結果一致。"""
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


def _setup(migrated_engine, test_database_url, tmp_path):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url, storage_root=tmp_path))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com',:h)"),
            {"h": h},
        )
        for u in ("fd1", "fd2"):
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,'front_desk','0',:u,:h)"), {"u": u, "h": h})
    member = TestClient(app)
    assert member.post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": PW}).status_code == 200
    res = member.post(
        "/api/v1/category-applications", data={"category": "senior"}, files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")}
    )
    assert res.status_code == 201
    clients = []
    for u in ("fd1", "fd2"):
        c = TestClient(app)
        assert c.post("/api/v1/auth/staff/login", json={"username": u, "password": PW}).status_code == 200
        clients.append(c)
    return res.json()["id"], clients


@pytest.mark.parametrize(
    "bodies",
    [
        ({"decision": "approve"}, {"decision": "approve"}),
        ({"decision": "approve"}, {"decision": "reject", "reason": "不符"}),
    ],
)
def test_並行審核同一筆_恰一個成功(migrated_engine, test_database_url, tmp_path, bodies):
    try:
        app_id, clients = _setup(migrated_engine, test_database_url, tmp_path)
        barrier = Barrier(2)

        def go(args):
            client, body = args
            barrier.wait()
            r = client.post(f"/api/v1/category-applications/{app_id}/review", json=body)
            return r.status_code, (r.json().get("error") or {}).get("code")

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(go, zip(clients, bodies)))
        assert sorted(code for code, _ in results) == [200, 409]
        assert [c for s, c in results if s == 409] == ["ALREADY_REVIEWED"]
        winner = 0 if results[0][0] == 200 else 1
        with migrated_engine.connect() as c:
            status, reviewer = c.execute(text("SELECT status, reviewer_id FROM category_application")).one()
            category = c.execute(text("SELECT category FROM member")).scalar()
            winner_id = c.execute(text("SELECT id FROM staff WHERE username=:u"), {"u": f"fd{winner + 1}"}).scalar()
        assert reviewer == winner_id
        expected = ("approved", "senior") if bodies[winner]["decision"] == "approve" else ("rejected", "general")
        assert (status, category) == expected
    finally:
        truncate_business_tables(migrated_engine)
