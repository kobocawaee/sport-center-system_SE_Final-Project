"""Story 2.9：站內通知（NotificationService、GET /notifications/me、seed）。"""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.cli.main import main
from app.main import create_app
from app.modules.identity.notification_service import EVENT_TYPES, NotificationService
from app.platform.auth import hash_password
from app.platform.errors import DomainError
from app.platform.notify import NoopNotifier, get_notifier, register_notifier
from app.platform.settings import Settings
from app.platform.uow import open_uow
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/notifications/me"
PW = "Abc12345"
T0 = datetime(2026, 11, 14, 2, 0, tzinfo=timezone.utc)  # 台北 10:00
START = datetime(2026, 11, 20, 11, 0, tzinfo=timezone.utc)  # 台北 19:00

VALID = {
    "waitlist_promoted": {"course_name": "瑜伽", "session_start": START, "deadline": START - timedelta(days=1)},
    "promotion_expired": {"course_name": "瑜伽", "session_start": START},
    "waitlist_cancelled": {"course_name": "瑜伽", "session_start": START},
    "session_cancelled": {"course_name": "瑜伽", "session_start": START},
    "reservation_venue_closed": {"venue_name": "羽球場B", "reservation_start": START, "reason": "maintenance"},
    "violation_recorded": {"reason": "no_show", "source_name": "羽球場B", "occurred_at": START, "total_points": 2},
    "suspension_started": {"end_date": date(2026, 12, 19)},
}


class FixedClock:
    def __init__(self, now):
        self._now = now

    def now(self):
        return self._now


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    register_notifier(NotificationService())  # conftest 的 fixture 在測試前還原為 Noop，這裡明確註冊
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for name, email in [("甲", "a@x.com"), ("乙", "b@x.com")]:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02','0911111111',:e,:h)"),
                {"n": name, "e": email, "h": h},
            )
        c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd',:h)"), {"h": h})
    yield app, migrated_engine
    truncate_business_tables(migrated_engine)


def _ids(engine):
    with engine.connect() as c:
        return {r.email: r.id for r in c.execute(text("SELECT id,email FROM member"))}


def _count(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT count(*) FROM notification")).scalar_one()


def _insert_at(engine, member_id, event_type, content, created_at):
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO notification(member_id,event_type,content,created_at) VALUES (:m,:e,:c,:t)"),
            {"m": member_id, "e": event_type, "c": content, "t": created_at},
        )


def member_client(app, email="a@x.com"):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def test_啟動註冊的是_notification_service(env):
    assert isinstance(get_notifier(), NotificationService)


def test_conftest_每個測試開始時為_noop():
    assert isinstance(get_notifier(), NoopNotifier)


def test_交易內通知後業務失敗_通知一併回滾(env):
    app, engine = env
    mid = _ids(engine)["a@x.com"]
    with pytest.raises(DomainError):
        with open_uow(engine, FixedClock(T0)) as uow:
            uow.notifier.notify(uow, mid, "session_cancelled", VALID["session_cancelled"])
            raise DomainError("FORBIDDEN")
    assert _count(engine) == 0
    with open_uow(engine, FixedClock(T0)) as uow:  # 對照：正常離開則 commit
        uow.notifier.notify(uow, mid, "session_cancelled", VALID["session_cancelled"])
    assert _count(engine) == 1


@pytest.mark.parametrize("event_type", sorted(VALID))
def test_七種事件都能寫入_內文為事件當下文字(env, event_type):
    app, engine = env
    mid = _ids(engine)["a@x.com"]
    with open_uow(engine, FixedClock(T0)) as uow:
        NotificationService().notify(uow, mid, event_type, VALID[event_type])
    with engine.connect() as c:
        row = c.execute(text("SELECT event_type, content, created_at FROM notification")).one()
    assert row.event_type == event_type and row.created_at == T0
    assert row.content and "剩餘" not in row.content  # 只寫時間點，不放剩餘時間


def test_內文含關鍵資訊(env):
    app, engine = env
    mid = _ids(engine)["a@x.com"]
    with open_uow(engine, FixedClock(T0)) as uow:
        n = NotificationService()
        n.notify(uow, mid, "waitlist_promoted", VALID["waitlist_promoted"])
        n.notify(uow, mid, "reservation_venue_closed", VALID["reservation_venue_closed"])
        n.notify(uow, mid, "reservation_venue_closed", {**VALID["reservation_venue_closed"], "reason": "disabled"})
        n.notify(uow, mid, "violation_recorded", VALID["violation_recorded"])
        n.notify(uow, mid, "suspension_started", VALID["suspension_started"])
    with engine.connect() as c:
        contents = [r.content for r in c.execute(text("SELECT content FROM notification ORDER BY id"))]
    assert "2026/11/19 19:00 前完成繳費" in contents[0]  # 繳費期限（台北時間點）
    assert "因維修中" in contents[1] and "因停用" in contents[2]
    assert "未到場" in contents[3] and "累計 2 點" in contents[3]
    assert "2026/12/19" in contents[4]


@pytest.mark.parametrize(
    ("event_type", "payload"),
    [
        ("not_registered", {}),
        ("waitlist_promoted", {"course_name": "瑜伽", "session_start": START}),  # 缺 deadline
        ("waitlist_promoted", {**VALID["waitlist_promoted"], "deadline": "2026-11-19"}),  # 型別不符
        ("waitlist_promoted", {**VALID["waitlist_promoted"], "deadline": datetime(2026, 11, 19)}),  # 無時區
        ("reservation_venue_closed", {**VALID["reservation_venue_closed"], "reason": "other"}),
        ("violation_recorded", {**VALID["violation_recorded"], "total_points": -1}),
        ("suspension_started", {"end_date": START}),  # datetime 不是 date
    ],
)
def test_未登錄或payload不合_拋錯且不寫入(env, event_type, payload):
    app, engine = env
    mid = _ids(engine)["a@x.com"]
    with pytest.raises(ValueError) as exc:
        with open_uow(engine, FixedClock(T0)) as uow:
            NotificationService().notify(uow, mid, event_type, payload)
    assert "瑜伽" not in str(exc.value) and "2026" not in str(exc.value)  # 錯誤訊息不含 payload 的值
    assert _count(engine) == 0


def test_登錄表與測試資料一致():
    assert set(VALID) == set(EVENT_TYPES)


def test_三則通知依時間新到舊_含事件類型與內容(env):
    app, engine = env
    a = _ids(engine)["a@x.com"]
    _insert_at(engine, a, "session_cancelled", "中間", T0)
    _insert_at(engine, a, "promotion_expired", "最舊", T0 - timedelta(days=1))
    _insert_at(engine, a, "waitlist_cancelled", "最新", T0 + timedelta(days=1))
    res = member_client(app).get(URL)
    assert res.status_code == 200
    out = res.json()
    assert [n["content"] for n in out] == ["最新", "中間", "最舊"]
    assert out[0]["event_type"] == "waitlist_cancelled"
    assert set(out[0]) == {"id", "event_type", "content", "created_at"}
    assert out[1]["created_at"] == "2026-11-14T10:00:00+08:00"


def test_同時間以_id_由大到小(env):
    app, engine = env
    a = _ids(engine)["a@x.com"]
    for c in ("先", "後"):
        _insert_at(engine, a, "session_cancelled", c, T0)
    assert [n["content"] for n in member_client(app).get(URL).json()] == ["後", "先"]


def test_看不到別人的通知(env):
    app, engine = env
    ids = _ids(engine)
    _insert_at(engine, ids["b@x.com"], "session_cancelled", "乙的通知", T0)
    res = member_client(app, "a@x.com").get(URL)
    assert res.status_code == 200 and res.json() == []
    assert "乙的通知" not in res.text
    assert [n["content"] for n in member_client(app, "b@x.com").get(URL).json()] == ["乙的通知"]


def test_超過上限只回最新_200_則(env):
    app, engine = env
    a = _ids(engine)["a@x.com"]
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO notification(member_id,event_type,content,created_at) "
                 "SELECT :m,'session_cancelled','第'||g, CAST(:t AS timestamptz) + g * interval '1 minute' "
                 "FROM generate_series(1,201) g"),
            {"m": a, "t": T0},
        )
    out = member_client(app).get(URL).json()
    assert len(out) == 200
    assert out[0]["content"] == "第201"  # 含最新一則
    assert "第1" not in [n["content"] for n in out]  # 最舊一則被截掉


def test_payload_不是_dict_拋_ValueError且不寫入(env):
    app, engine = env
    mid = _ids(engine)["a@x.com"]
    for bad in (None, [], "x"):
        with pytest.raises(ValueError):
            with open_uow(engine, FixedClock(T0)) as uow:
                NotificationService().notify(uow, mid, "session_cancelled", bad)
    assert _count(engine) == 0


def test_沒有通知回空陣列(env):
    app, _ = env
    assert member_client(app).get(URL).json() == []


def test_訪客401_員工403_不回資料(env):
    app, engine = env
    _insert_at(engine, _ids(engine)["a@x.com"], "session_cancelled", "祕密內文", T0)
    guest = TestClient(app).get(URL)
    assert guest.status_code == 401 and guest.json()["error"]["code"] == "UNAUTHENTICATED"
    staff = TestClient(app)
    assert staff.post("/api/v1/auth/staff/login", json={"username": "fd", "password": PW}).status_code == 200
    res = staff.get(URL)
    assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN"
    assert "祕密內文" not in guest.text + res.text


def test_seed_示範通知涵蓋七種事件且冪等(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    try:
        s = Settings(app_env="test", database_url=test_database_url)
        assert main(["seed-demo"], s) == 0
        assert _count(migrated_engine) == 7
        assert main(["seed-demo"], s) == 0
        assert _count(migrated_engine) == 7
        with migrated_engine.connect() as c:
            types = {r.event_type for r in c.execute(text("SELECT event_type FROM notification"))}
        assert types == set(EVENT_TYPES)
    finally:
        truncate_business_tables(migrated_engine)
