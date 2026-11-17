"""Story 7.4：違規點數與停權摘要（AC1～AC4）。

偏離 epics：不改 GET /members/me、GET /members?q=，改走 compliance 的 GET /violations/summary（會員本人）
與 GET /members/{member_id}/suspension（員工）；兩者回同樣兩欄，見 spec-7-4。
"""
import pytest
from sqlalchemy import text

from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from tests.integration.test_reservations import NOW, at, client, code, env, mid  # noqa: F401  env 為 fixture
from tests.integration.test_suspension import minutes, rec, suspend, suspensions
from tests.integration.test_violations import add_staff, revoke, same_tick

pytestmark = pytest.mark.integration
SUMMARY = "/api/v1/violations/summary"
STAFF = "/api/v1/members/{}/suspension"


@pytest.fixture(autouse=True)
def _notifier():
    register_notifier(NotificationService())


def mine(app, who="m@x.com"):
    return client(app, who).get(SUMMARY)


def of(app, engine, member_email="m@x.com", who="front_desk"):
    return client(app, who).get(STAFF.format(mid(engine, member_email)))


# ---- AC1、AC2：會員本人 ----

def test_AC1_有2點無停權(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    rec(engine, m, 1, minutes(0))
    rec(engine, m, 2, minutes(1))
    res = mine(app)
    assert res.status_code == 200
    assert res.json() == {"violation_points": 2, "suspension_end_date": None}


def test_沒有任何違規_0點無停權(env):
    app, _ = env
    assert mine(app).json() == {"violation_points": 0, "suspension_end_date": None}


def test_AC2_停權中_含結束日_點數為停權開始後的計算結果(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)  # 3 點觸發停權 2026-11-05 ～ 2026-12-04
    assert mine(app).json() == {"violation_points": 0, "suspension_end_date": "2026-12-04"}
    rec(engine, m, 200, minutes(10))  # 停權後再 1 點
    assert mine(app).json() == {"violation_points": 1, "suspension_end_date": "2026-12-04"}


def test_同一次排程記5筆_點數以違規id判斷_停權後算2點(env):
    """同一個 now 記 v1～v5（v3 觸發停權）：created_at 全相同，只有以 id 判斷才得到 2（v4、v5）。"""
    app, engine = env
    same_tick(engine, mid(engine, "m@x.com"), 5)
    assert mine(app).json() == {"violation_points": 2, "suspension_end_date": "2026-12-04"}
    assert of(app, engine).json() == {"violation_points": 2, "suspension_end_date": "2026-12-04"}


def test_只看到自己的_不受其他會員影響(env):
    app, engine = env
    rec(engine, mid(engine, "o@x.com"), 1, minutes(0))
    assert mine(app).json() == {"violation_points": 0, "suspension_end_date": None}


# ---- 停權結束日的邊界（一律經 active_suspension）----

@pytest.mark.parametrize(
    "clock_at, expected",
    [
        (at("2026-12-04", 23, 59), "2026-12-04"),  # 結束日當天仍回結束日
        (at("2026-12-05", 0, 0), None),            # 隔天已期滿
    ],
)
def test_結束日當天仍回結束日_隔天回null(env, clock_at, expected):
    app, engine = env
    suspend(engine, mid(engine, "m@x.com"))
    app.state.clock = FixedClock(clock_at)
    assert mine(app).json()["suspension_end_date"] == expected
    assert of(app, engine).json()["suspension_end_date"] == expected


def test_已期滿的停權回null_點數仍為停權後的計算結果(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    rec(engine, m, 200, minutes(10))
    app.state.clock = FixedClock(at("2026-12-20", 10))
    assert mine(app).json() == {"violation_points": 1, "suspension_end_date": None}


def test_已取消的停權回null(env):
    app, engine = env
    v = same_tick(engine, mid(engine, "m@x.com"), 3)
    assert mine(app).json()["suspension_end_date"] == "2026-12-04"
    assert revoke(app, v[1]).status_code == 200
    assert suspensions(engine)[0]["cancelled"] is True
    assert mine(app).json() == {"violation_points": 2, "suspension_end_date": None}
    assert of(app, engine).json() == {"violation_points": 2, "suspension_end_date": None}


# ---- AC3：員工 ----

@pytest.mark.parametrize("who", ["front_desk", "ops_manager"])
def test_AC3_員工查會員_同樣兩欄(env, who):
    app, engine = env
    add_staff(engine, "ops_manager", "ops_manager")
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    rec(engine, m, 200, minutes(10))
    res = of(app, engine, who=who)
    assert res.status_code == 200
    assert res.json() == {"violation_points": 1, "suspension_end_date": "2026-12-04"}
    assert of(app, engine, "o@x.com", who=who).json() == {"violation_points": 0, "suspension_end_date": None}


def test_員工查會員不存在_404(env):
    app, _ = env
    res = client(app, "front_desk").get(STAFF.format(999999999))
    assert res.status_code == 404 and code(res) == "NOT_FOUND"


def test_員工查詢違規清單附會員基本資料(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    rec(engine, m, 1, minutes(0))
    with engine.connect() as c:
        no = c.execute(text("SELECT member_no FROM member WHERE id=:i"), {"i": m}).scalar_one()
    expected = {"id": m, "member_no": no, "name": "m"}
    staff = client(app, "front_desk").get("/api/v1/violations", params={"member": no}).json()
    assert staff["member"] == expected and len(staff["items"]) == 1
    own = client(app, "m@x.com").get("/api/v1/violations").json()
    assert own["member"] == expected


# ---- AC4：權限 ----

def test_AC4_會員呼叫別人的suspension_403_查自己也403(env):
    app, engine = env
    c = client(app, "m@x.com")
    for target in ("o@x.com", "m@x.com"):
        res = c.get(STAFF.format(mid(engine, target)))
        assert res.status_code == 403 and code(res) == "FORBIDDEN"


def test_AC4_教練與系統管理員403_訪客401(env):
    app, engine = env
    add_staff(engine, "coach", "coach")
    target = STAFF.format(mid(engine, "m@x.com"))
    for who in ("coach", "sys_admin"):
        res = client(app, who).get(target)
        assert res.status_code == 403 and code(res) == "FORBIDDEN"
        assert "violation_points" not in res.text
    res = client(app, "guest").get(target)
    assert res.status_code == 401 and code(res) == "UNAUTHENTICATED"


def test_403先於參數驗證_非整數id_無權者仍403_有權者400(env):
    app, engine = env
    add_staff(engine, "coach", "coach")
    for who in ("m@x.com", "coach", "sys_admin"):
        res = client(app, who).get("/api/v1/members/abc/suspension")
        assert res.status_code == 403, who
    assert client(app, "guest").get("/api/v1/members/abc/suspension").status_code == 401
    assert client(app, "front_desk").get("/api/v1/members/abc/suspension").status_code == 400


def test_member_id超出範圍_有權者400(env):
    app, _ = env
    c = client(app, "front_desk")
    for bad in ("0", "-1", str(2**63)):
        assert c.get(f"/api/v1/members/{bad}/suspension").status_code == 400, bad
    assert c.get(f"/api/v1/members/{2**63 - 1}/suspension").status_code == 404  # 上界本身合法，只是查無


def test_員工呼叫violations_summary_403_訪客401(env):
    app, engine = env
    add_staff(engine, "coach", "coach")
    add_staff(engine, "ops_manager", "ops_manager")
    for who in ("front_desk", "coach", "ops_manager", "sys_admin"):
        res = client(app, who).get(SUMMARY)
        assert res.status_code == 403 and code(res) == "FORBIDDEN", who
    assert client(app, "guest").get(SUMMARY).status_code == 401
