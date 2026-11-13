"""Story 2.6：申請身分別、上傳與下載證明文件。儲存根目錄一律用暫存目錄，不寫進專案的 storage/。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.settings import Settings
from app.platform.storage import MAX_FILE_BYTES
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/category-applications"
PW = "Abc12345"
PDF = b"%PDF-1.4\n" + b"x" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 100
JPG = b"\xff\xd8\xff\xe0" + b"x" * 100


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
        for username, role in [("fd", "front_desk"), ("co", "coach"), ("om", "ops_manager")]:
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,:r,'0',:u,:h)"),
                {"u": username, "r": role, "h": h},
            )
    yield app, migrated_engine, tmp_path
    truncate_business_tables(migrated_engine)


def member_client(app, email="a@x.com"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def staff_client(app, username):
    c = TestClient(app)
    assert c.post("/api/v1/auth/staff/login", json={"username": username, "password": PW}).status_code == 200
    return c


def upload(client, content=PDF, name="proof.pdf", category="senior"):
    return client.post(URL, data={"category": category}, files={"file": (name, content, "application/octet-stream")})


def files_in(root):
    cert = root / "certificates"
    return sorted(cert.iterdir()) if cert.exists() else []


def test_申請成功_201_pending_檔名為UUID_身分別不變(env):
    app, engine, root = env
    c = member_client(app)
    res = upload(c, PDF + b"y" * 2_000_000)
    assert res.status_code == 201
    out = res.json()
    assert out["status"] == "pending" and out["category"] == "senior" and out["reject_reason"] is None
    assert "document_path" not in out
    [saved] = files_in(root)
    assert saved.suffix == ".pdf" and len(saved.stem) == 36
    with engine.connect() as conn:
        assert conn.execute(text("SELECT category FROM member WHERE email='a@x.com'")).scalar() == "general"
        assert conn.execute(text("SELECT document_path FROM category_application")).scalar() == f"certificates/{saved.name}"
    me = c.get("/api/v1/members/me").json()
    assert me["category"] == "general"
    assert me["latest_application"]["status"] == "pending" and me["latest_application"]["id"] == out["id"]
    assert me["latest_application"]["created_at"].endswith("+08:00")


def test_沒申請過_latest_application為null(env):
    app, _, _ = env
    assert member_client(app).get("/api/v1/members/me").json()["latest_application"] is None


@pytest.mark.parametrize("content,name", [(PDF, "a.pdf"), (PNG, "a.png"), (JPG, "a.jpg"), (JPG, "a.JPEG")])
def test_三種格式皆可上傳(env, content, name):
    app, _, root = env
    assert upload(member_client(app), content, name).status_code == 201
    assert len(files_in(root)) == 1


def test_剛好5MB接受_多1位元組422(env):
    app, _, root = env
    ok = upload(member_client(app), PDF + b"x" * (MAX_FILE_BYTES - len(PDF)))
    assert ok.status_code == 201
    big = upload(member_client(app, "b@x.com"), PDF + b"x" * (MAX_FILE_BYTES + 1 - len(PDF)))
    assert big.status_code == 422 and big.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert len(files_in(root)) == 1


def test_遠超上限_邊讀邊停_不寫檔(env):
    app, _, root = env
    res = upload(member_client(app), PDF + b"x" * (MAX_FILE_BYTES * 2))
    assert res.status_code == 422 and res.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert files_in(root) == []


@pytest.mark.parametrize(
    "content,name", [(b"MZ" + b"x" * 50, "a.exe"), (PDF, "a.png"), (PNG, "a.pdf"), (PDF, "noext"), (PNG, "a.gif")]
)
def test_格式不符_422_不寫檔(env, content, name):
    app, engine, root = env
    res = upload(member_client(app), content, name)
    assert res.status_code == 422 and res.json()["error"]["code"] == "FILE_TYPE_NOT_ALLOWED"
    assert files_in(root) == []
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM category_application")).scalar() == 0


def test_已有pending_409_且不留孤兒檔(env):
    app, _, root = env
    c = member_client(app)
    assert upload(c).status_code == 201
    res = upload(c, PNG, "b.png", "disabled")
    assert res.status_code == 409 and res.json()["error"]["code"] == "APPLICATION_PENDING"
    assert len(files_in(root)) == 1


def test_變更申請與無效目標(env):
    app, engine, root = env
    with engine.begin() as conn:
        conn.execute(text("UPDATE member SET category='senior' WHERE email='a@x.com'"))
    c = member_client(app)
    for cat in ("senior", "general"):
        res = upload(c, category=cat)
        assert res.status_code == 422 and res.json()["error"]["code"] == "INVALID_TARGET_CATEGORY"
    assert files_in(root) == []
    assert upload(c, category="disabled").status_code == 201


def test_未知身分別與缺欄位_400(env):
    app, _, root = env
    c = member_client(app)
    assert upload(c, category="vip").status_code == 400
    assert c.post(URL, data={"category": "senior"}).status_code == 400
    assert c.post(URL, files={"file": ("a.pdf", PDF)}).status_code == 400
    assert c.post(URL, json={"category": "senior"}).status_code == 400
    assert files_in(root) == []


def test_上傳權限_訪客401_員工403(env):
    app, _, _ = env
    assert upload(TestClient(app)).status_code == 401
    assert upload(staff_client(app, "fd")).status_code == 403


def test_下載權限矩陣(env):
    app, _, _ = env
    owner = member_client(app)
    app_id = upload(owner).json()["id"]
    url = f"{URL}/{app_id}/certificate"
    res = owner.get(url)
    assert res.status_code == 200 and res.content == PDF
    assert res.headers["cache-control"] == "no-store" and res.headers["content-type"] == "application/pdf"
    assert member_client(app, "b@x.com").get(url).status_code == 404
    assert staff_client(app, "co").get(url).status_code == 403
    assert staff_client(app, "om").get(url).status_code == 403
    assert TestClient(app).get(url).status_code == 401
    fd = staff_client(app, "fd").get(url)
    assert fd.status_code == 200 and fd.content == PDF and fd.headers["cache-control"] == "no-store"
    assert owner.get(f"{URL}/999999/certificate").status_code == 404


def test_下載png_content_type(env):
    app, _, _ = env
    c = member_client(app)
    app_id = upload(c, PNG, "a.png").json()["id"]
    assert c.get(f"{URL}/{app_id}/certificate").headers["content-type"] == "image/png"


def test_檔案遺失_404(env):
    app, _, root = env
    c = member_client(app)
    app_id = upload(c).json()["id"]
    files_in(root)[0].unlink()
    assert c.get(f"{URL}/{app_id}/certificate").status_code == 404


def test_不對外提供storage靜態目錄(env):
    app, _, root = env
    c = member_client(app)
    upload(c)
    [saved] = files_in(root)
    assert TestClient(app).get(f"/storage/certificates/{saved.name}").status_code == 404
    assert c.get("/storage/certificates/00000000-0000-0000-0000-000000000000.pdf").status_code == 404


@pytest.mark.parametrize("final_status", ["rejected", "approved"])
def test_非pending的申請不擋新申請_且最近一筆為最新(env, final_status):
    app, engine, root = env
    c = member_client(app)
    first = upload(c).json()
    with engine.begin() as conn:
        conn.execute(text("UPDATE category_application SET status=:s WHERE id=:i"), {"s": final_status, "i": first["id"]})
    res = upload(c, PNG, "b.png", "disabled")
    assert res.status_code == 201 and res.json()["status"] == "pending"
    assert len(files_in(root)) == 2
    latest = c.get("/api/v1/members/me").json()["latest_application"]
    assert latest["id"] == res.json()["id"] and latest["category"] == "disabled" and latest["status"] == "pending"


def test_PATCH_members_me_回應帶最近一筆申請(env):
    app, _, _ = env
    c = member_client(app)
    app_id = upload(c).json()["id"]
    res = c.patch("/api/v1/members/me", json={"phone": "0922222222"})
    assert res.status_code == 200
    assert res.json()["phone"] == "0922222222"
    assert res.json()["latest_application"]["id"] == app_id and res.json()["latest_application"]["status"] == "pending"


def test_資料庫寫入失敗_刪掉剛寫的檔(env, monkeypatch):
    from app.modules.identity import repository

    app, engine, root = env

    def boom(*args, **kwargs):
        raise RuntimeError("模擬資料庫失敗")

    monkeypatch.setattr(repository, "insert_application", boom)
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": PW}).status_code == 200
    assert upload(c).status_code == 500
    assert files_in(root) == []
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM category_application")).scalar() == 0


def test_系統管理員下載證明文件_403_員工權限檢查先於404(env):
    app, engine, _ = env
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('sa','sys_admin','0','sa',:h)"),
            {"h": hash_password(PW)},
        )
    app_id = upload(member_client(app)).json()["id"]
    assert staff_client(app, "sa").get(f"{URL}/{app_id}/certificate").status_code == 403
    # 無權限的員工即使查不存在的 id 也是 403，不是 404
    assert staff_client(app, "co").get(f"{URL}/999999/certificate").status_code == 403
