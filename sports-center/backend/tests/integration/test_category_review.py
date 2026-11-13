"""Story 2.7：待審清單與審核。儲存根目錄一律用暫存目錄。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/category-applications"
PW = "Abc12345"
PDF = b"%PDF-1.4\n" + b"x" * 100


@pytest.fixture
def env(migrated_engine, test_database_url, tmp_path):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url, storage_root=tmp_path))
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for name, email in [("甲", "a@x.com"), ("乙", "b@x.com")]:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                {"n": name, "e": email, "h": h},
            )
        for username, role in [("fd", "front_desk"), ("co", "coach"), ("om", "ops_manager"), ("sa", "sys_admin")]:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,:r,'0',:u,:h)"),
                {"u": username, "r": role, "h": h},
            )
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def member_client(app, email="a@x.com"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def staff_client(app, username="fd"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/staff/login", json={"username": username, "password": PW}).status_code == 200
    return c


def apply(client, category="senior"):
    res = client.post(URL, data={"category": category}, files={"file": ("a.pdf", PDF, "application/pdf")})
    assert res.status_code == 201
    return res.json()["id"]


def review(client, app_id, **body):
    return client.post(f"{URL}/{app_id}/review", json=body)


def row(engine, app_id):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM category_application WHERE id=:i"), {"i": app_id}).mappings().one()


def category_of(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT category FROM member WHERE email=:e"), {"e": email}).scalar()


def test_核准_狀態與審核資訊與會員身分別(env):
    app, engine = env
    app_id = apply(member_client(app))
    res = review(staff_client(app), app_id, decision="approve")
    assert res.status_code == 200 and res.json()["status"] == "approved"
    r = row(engine, app_id)
    with engine.connect() as c:
        fd_id = c.execute(text("SELECT id FROM staff WHERE username='fd'")).scalar()
    assert r["reviewer_id"] == fd_id and r["reviewed_at"] is not None and r["reject_reason"] is None
    assert category_of(engine, "a@x.com") == "senior"
    assert member_client(app).get("/api/v1/members/me").json()["category"] == "senior"


def test_駁回_身分別不變_會員看得到原因_可再申請(env):
    app, engine = env
    m = member_client(app)
    app_id = apply(m)
    res = review(staff_client(app), app_id, decision="reject", reason="  證件模糊 ")
    assert res.status_code == 200 and res.json()["status"] == "rejected" and res.json()["reject_reason"] == "證件模糊"
    r = row(engine, app_id)
    assert r["reviewer_id"] is not None and r["reviewed_at"] is not None
    assert category_of(engine, "a@x.com") == "general"
    latest = m.get("/api/v1/members/me").json()["latest_application"]
    assert latest["status"] == "rejected" and latest["reject_reason"] == "證件模糊"
    apply(m)  # 舊的已非 pending，可再送


@pytest.mark.parametrize("body", [{"decision": "reject"}, {"decision": "reject", "reason": ""}, {"decision": "reject", "reason": "   "}])
def test_駁回無原因_422_狀態不變(env, body):
    app, engine = env
    app_id = apply(member_client(app))
    res = review(staff_client(app), app_id, **body)
    assert res.status_code == 422 and res.json()["error"]["code"] == "REASON_REQUIRED"
    assert row(engine, app_id)["status"] == "pending"


def test_已審核再審核_409(env):
    app, engine = env
    fd = staff_client(app)
    app_id = apply(member_client(app))
    assert review(fd, app_id, decision="approve").status_code == 200
    for body in ({"decision": "approve"}, {"decision": "reject", "reason": "x"}):
        res = review(fd, app_id, **body)
        assert res.status_code == 409 and res.json()["error"]["code"] == "ALREADY_REVIEWED"
    assert row(engine, app_id)["status"] == "approved"


def test_不存在_404_未知決定_400(env):
    app, _ = env
    fd = staff_client(app)
    assert review(fd, 999999, decision="approve").status_code == 404
    assert review(fd, 1, decision="maybe").status_code == 400
    assert fd.post(f"{URL}/1/review", json={}).status_code == 400


def test_senior改申請local_resident_核准後取代(env):
    app, engine = env
    with engine.begin() as c:
        c.execute(text("UPDATE member SET category='senior' WHERE email='a@x.com'"))
    app_id = apply(member_client(app), "local_resident")
    assert review(staff_client(app), app_id, decision="approve").status_code == 200
    assert category_of(engine, "a@x.com") == "local_resident"


def test_待審清單_欄位與由舊到新排序_排除已審核(env):
    app, engine = env
    first = apply(member_client(app, "b@x.com"), "disabled")
    second = apply(member_client(app, "a@x.com"), "senior")
    with engine.begin() as c:
        c.execute(text("UPDATE category_application SET created_at = created_at - interval '1 day' WHERE id=:i"), {"i": second})
        c.execute(
            text("INSERT INTO category_application (member_id,category,document_path,status) VALUES (1,'senior','certificates/x.pdf','approved')")
        )
    res = staff_client(app).get(URL, params={"status": "pending"})
    assert res.status_code == 200
    items = res.json()
    assert [i["id"] for i in items] == [second, first]  # 較早申請者在前，已審核的不列
    a = items[0]
    assert set(a) == {"id", "member_no", "member_name", "member_category", "document_type", "category", "created_at"}
    assert a["member_name"] == "甲" and a["member_no"].startswith("M") and a["member_category"] == "general"
    assert a["category"] == "senior" and a["created_at"].endswith("+08:00") and a["document_type"] == "pdf"


def test_空清單回空陣列(env):
    app, _ = env
    res = staff_client(app).get(URL)
    assert res.status_code == 200 and res.json() == []


def test_權限_訪客401_其他角色403_不回資料(env):
    app, engine = env
    app_id = apply(member_client(app))
    callers = [(TestClient(app), 401)] + [
        (c, 403) for c in (member_client(app), staff_client(app, "co"), staff_client(app, "om"), staff_client(app, "sa"))
    ]
    for client, expected in callers:
        for res in (client.get(URL), review(client, app_id, decision="approve")):
            assert res.status_code == expected
            assert "member_no" not in res.text and "senior" not in res.text
    assert row(engine, app_id)["status"] == "pending"


def test_sys_admin不能下載證明文件_維持403(env):
    app, _ = env
    app_id = apply(member_client(app))
    assert staff_client(app, "sa").get(f"{URL}/{app_id}/certificate").status_code == 403


def test_證明文件下載_inline加安全標頭(env):
    app, _ = env
    app_id = apply(member_client(app))
    res = staff_client(app).get(f"{URL}/{app_id}/certificate")
    assert res.status_code == 200
    h = res.headers
    assert h["cache-control"] == "no-store" and h["x-content-type-options"] == "nosniff"
    assert h["content-disposition"] == f'inline; filename="certificate-{app_id}.pdf"'  # 不改 attachment：圖片內嵌、PDF 新分頁
    assert "default-src 'none'" in h["content-security-policy"] and "sandbox" not in h["content-security-policy"]
    assert h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer"
    assert h["cross-origin-resource-policy"] == "same-origin"


@pytest.mark.parametrize(
    "body",
    [{"decision": "reject", "reason": "x" * 501}, {"decision": "reject", "reason": "不符\x00"}],
)
def test_駁回原因過長或含NUL_400_狀態不變(env, body):
    app, engine = env
    app_id = apply(member_client(app))
    res = review(staff_client(app), app_id, **body)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert row(engine, app_id)["status"] == "pending"


def test_駁回原因剛好500字可通過(env):
    app, _ = env
    app_id = apply(member_client(app))
    assert review(staff_client(app), app_id, decision="reject", reason="x" * 500).status_code == 200


def test_待審清單_status非pending_400(env):
    app, _ = env
    fd = staff_client(app)
    for value in ("approved", "rejected", "all"):
        res = fd.get(URL, params={"status": value})
        assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("ext,expected", [("jpg", "image"), ("png", "image"), ("pdf", "pdf")])
def test_待審清單_document_type依副檔名(env, ext, expected):
    app, engine = env
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO category_application (member_id,category,document_path,status) "
                "VALUES (1,'senior',:p,'pending')"
            ),
            {"p": f"certificates/x.{ext}"},
        )
    items = staff_client(app).get(URL).json()
    assert [i["document_type"] for i in items] == [expected]
