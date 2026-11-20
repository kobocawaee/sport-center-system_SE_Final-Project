"""Story 9.2：規則參數 `GET /rule-parameters`、`PUT /rule-parameters/{key}`。

改參數的測試一律在 finally 還原（rule_parameter 不會被 truncate）；log 表會被 truncate。
AC 對應：1～3 範圍、4 log、5 trigger、6 回滾、7 不回溯（繳費期限）、8 每日上限（真實預約流程）、9 權限見 test_permission_matrix.py。
"""
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)  # 星期四
PW = "Abc12345"
BASE = "/api/v1/rule-parameters"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]
ALL_KEYS = [
    "reservation_window_days", "reservation_daily_cap_hours", "payment_deadline_hours", "checkin_window_minutes",
    "punch_card_fee_rate", "suspension_threshold", "suspension_days", "reservation_cancel_refund_days_before",
    "session_cancel_refund_hours_before", "waitlist_cutoff_hours",
]
JSON = {"content-type": "application/json"}


def _values(engine) -> dict[str, str]:
    with engine.connect() as c:
        return {k: v for k, v in c.execute(text("SELECT param_key, param_value FROM rule_parameter")).all()}


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    snapshot = _values(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for r in ROLES:
            c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"), {"r": r, "h": h})
        c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"), {"h": h})
        c.execute(
            text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                 "VALUES ('羽球場A','羽球場','reservation',4,'08:00','22:00','open',now())")
        )
        for tt, price in (("weekday", 200), ("holiday", 400)):
            c.execute(text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) SELECT id,:tt,:p,'2026-01-01',now() FROM venue"), {"tt": tt, "p": price})
    try:
        yield app, migrated_engine
    finally:  # rule_parameter 不會被 truncate：不論測試成敗都還原值與 updated_at 以外的內容
        with migrated_engine.begin() as c:
            for k, v in snapshot.items():
                c.execute(text("UPDATE rule_parameter SET param_value=:v WHERE param_key=:k"), {"v": v, "k": k})
        truncate_business_tables(migrated_engine)


def value(engine, key) -> str:
    return _values(engine)[key]


def logs(engine) -> list[dict]:
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM rule_parameter_log ORDER BY id")).mappings()]


def client(app, who, **kw) -> TestClient:
    c = TestClient(app, **kw)
    if who == "guest":
        return c
    if who == "m@x.com":
        assert c.post("/api/v1/auth/member/login", json={"email": who, "password": PW}).status_code == 200
    else:
        assert c.post("/api/v1/auth/staff/login", json={"username": who, "password": PW}).status_code == 200
    return c


def put(app, key, val, who="ops_manager"):
    return client(app, who).put(f"{BASE}/{key}", json={"value": val})


def code(res):
    return res.json()["error"]["code"]


# ---- AC 1～3：範圍 ----
def test_AC1_手續費比例(env):
    app, engine = env
    assert value(engine, "punch_card_fee_rate") == "0.10"
    for bad in (1.5, -0.1):
        res = put(app, "punch_card_fee_rate", bad)
        assert res.status_code == 422 and code(res) == "RULE_PARAMETER_OUT_OF_RANGE"
        assert value(engine, "punch_card_fee_rate") == "0.10" and logs(engine) == []
    res = put(app, "punch_card_fee_rate", 0.15)
    assert res.status_code == 200 and res.json()["value"] == 0.15
    assert value(engine, "punch_card_fee_rate") == "0.15"


def test_比例邊界與正規化(env):
    app, engine = env
    for v, stored in ((0, "0"), (1, "1"), (0.150, "0.15"), (0.05, "0.05")):
        assert put(app, "punch_card_fee_rate", v).status_code == 200
        assert value(engine, "punch_card_fee_rate") == stored
    assert put(app, "punch_card_fee_rate", 1.0000001).status_code == 422


def test_AC2_預約窗口天數(env):
    app, engine = env
    for bad in (0, -3, 7.5):
        assert put(app, "reservation_window_days", bad).status_code == 422
        assert value(engine, "reservation_window_days") == "14"
    assert put(app, "reservation_window_days", 7).status_code == 200
    assert value(engine, "reservation_window_days") == "7"
    assert put(app, "reservation_window_days", 5.0).status_code == 200  # 5.0 視為 5
    assert value(engine, "reservation_window_days") == "5"


@pytest.mark.parametrize("key", [k for k in ALL_KEYS if k != "punch_card_fee_rate"])
def test_AC3_整數參數0與負數被拒_超過上限被拒(env, key):
    app, engine = env
    before = value(engine, key)
    for bad in (0, -1, 7.5, 10**30):
        res = put(app, key, bad)
        assert res.status_code == 422 and code(res) == "RULE_PARAMETER_OUT_OF_RANGE", (key, bad)
    assert value(engine, key) == before and logs(engine) == []


def test_上限值本身可存_加一被拒(env):
    app, engine = env
    assert put(app, "payment_deadline_hours", 720).status_code == 200
    assert put(app, "payment_deadline_hours", 721).status_code == 422
    assert value(engine, "payment_deadline_hours") == "720"


# ---- 400／404 ----
MARK = "91357"  # 不會出現在回應其他位置的標記，用來確認錯誤訊息不回顯輸入值


@pytest.mark.parametrize(
    "body", [{"value": MARK}, {"value": None}, {"value": True}, {}, {"value": 7, "x": MARK}, {"value": [int(MARK)]}]
)
def test_非數字回400_訊息不含輸入值(env, body):
    app, engine = env
    res = client(app, "ops_manager").put(f"{BASE}/reservation_window_days", json=body)
    assert res.status_code == 400 and code(res) == "VALIDATION_ERROR"
    assert MARK not in res.text
    assert value(engine, "reservation_window_days") == "14"


def test_NaN與Infinity與壞JSON回400(env):
    app, _ = env
    for raw in ('{"value": NaN}', '{"value": Infinity}', "{bad"):
        res = client(app, "ops_manager").put(f"{BASE}/reservation_window_days", content=raw, headers=JSON)
        assert res.status_code == 400 and code(res) == "VALIDATION_ERROR", raw


def test_超長整數不回500(env):
    app, _ = env
    raw = '{"value": 1' + "0" * 400 + "}"
    res = client(app, "ops_manager").put(f"{BASE}/suspension_days", content=raw, headers=JSON)
    assert res.status_code in (400, 422)


def test_超過4300位的整數是壞JSON回400(env):
    app, engine = env
    raw = '{"value": 1' + "0" * 5000 + "}"  # 超過 Python 整數字串轉換上限
    res = client(app, "ops_manager").put(f"{BASE}/suspension_days", content=raw, headers=JSON)
    assert res.status_code == 400  # 平台層對 Python 解析失敗回 HTTP_ERROR（非 JSONDecodeError），狀態碼仍是 400，不是 500
    assert value(engine, "suspension_days") == "30" and logs(engine) == []


def test_負零不存成負0(env):
    app, engine = env
    res = client(app, "ops_manager").put(f"{BASE}/punch_card_fee_rate", content='{"value": -0.0}', headers=JSON)
    assert res.status_code == 200 and value(engine, "punch_card_fee_rate") == "0"
    assert [l["new_value"] for l in logs(engine)] == ["0"]


def test_不存在的key回404(env):
    app, engine = env
    res = put(app, "nope", 5)
    assert res.status_code == 404 and code(res) == "NOT_FOUND" and logs(engine) == []


def test_AC9旁證_無權者帶壞參數或不存在key也是401或403(env):
    app, engine = env
    for who, status in (("guest", 401), ("m@x.com", 403), ("front_desk", 403), ("coach", 403), ("sys_admin", 403)):
        c = client(app, who)
        assert c.get(BASE).status_code == status
        for path, body in (("reservation_window_days", {"value": "abc"}), ("nope", {"value": 1}), ("reservation_window_days", {"value": 7})):
            assert c.put(f"{BASE}/{path}", json=body).status_code == status, (who, path)
    assert value(engine, "reservation_window_days") == "14" and logs(engine) == []


# ---- GET ----
def test_GET列出10個參數含範圍與說明(env):
    app, _ = env
    res = client(app, "ops_manager").get(BASE)
    assert res.status_code == 200
    rows = {r["key"]: r for r in res.json()}
    assert sorted(rows) == sorted(ALL_KEYS)
    fee = rows["punch_card_fee_rate"]
    assert (fee["min"], fee["max"], fee["integer"], fee["value"], fee["value_type"]) == (0, 1, False, 0.1, "decimal")
    assert fee["description"]
    cap = rows["reservation_daily_cap_hours"]
    assert (cap["min"], cap["max"], cap["integer"], cap["value"]) == (1, 24, True, 2)


def test_GET與PUT回傳生效方式(env):
    app, _ = env
    rows = {r["key"]: r for r in client(app, "ops_manager").get(BASE).json()}
    new_only = {"reservation_window_days", "reservation_daily_cap_hours", "payment_deadline_hours"}
    for k in ALL_KEYS:
        assert rows[k]["effect"] == ("new_only" if k in new_only else "immediate"), k
    res = put(app, "checkin_window_minutes", 20)
    assert res.status_code == 200 and res.json()["effect"] == "immediate"


# ---- AC 4：log ----
def test_AC4_修改成功寫一列log(env):
    app, engine = env
    assert put(app, "reservation_window_days", 7).status_code == 200
    (row,) = logs(engine)
    with engine.connect() as c:
        om = c.execute(text("SELECT id FROM staff WHERE username='ops_manager'")).scalar_one()
    assert (row["param_key"], row["old_value"], row["new_value"], row["changed_by"]) == ("reservation_window_days", "14", "7", om)
    assert row["changed_at"] == NOW
    assert put(app, "reservation_window_days", 9).status_code == 200
    assert [(r["old_value"], r["new_value"]) for r in logs(engine)] == [("14", "7"), ("7", "9")]


def test_值相同不寫log_updated_at不變(env):
    app, engine = env
    before = client(app, "ops_manager").get(BASE).json()
    assert put(app, "reservation_window_days", 14).status_code == 200
    assert put(app, "punch_card_fee_rate", 0.1).status_code == 200  # "0.10" 與 0.1 等值
    assert put(app, "punch_card_fee_rate", 0.100).status_code == 200
    assert logs(engine) == []
    assert client(app, "ops_manager").get(BASE).json() == before
    assert value(engine, "punch_card_fee_rate") == "0.10"  # 沒被改寫


def test_修改後value_type不變且updated_at更新(env):
    app, engine = env
    before = {r["key"]: r for r in client(app, "ops_manager").get(BASE).json()}["reservation_window_days"]
    res = put(app, "reservation_window_days", 7)
    assert res.json()["value_type"] == before["value_type"] == "int"
    with engine.connect() as c:
        assert c.execute(text("SELECT value_type, updated_at FROM rule_parameter WHERE param_key='reservation_window_days'")).one() == ("int", NOW)


# ---- AC 5：trigger（直接用 SQL） ----
def test_AC5_trigger拒絕UPDATE與DELETE(env):
    app, engine = env
    assert put(app, "reservation_window_days", 7).status_code == 200
    for sql in ("UPDATE rule_parameter_log SET new_value='1'", "DELETE FROM rule_parameter_log"):
        with pytest.raises(DBAPIError, match="append-only"):
            with engine.begin() as c:
                c.execute(text(sql))
    assert len(logs(engine)) == 1


# ---- AC 6：回滾 ----
def test_AC6_log寫入失敗時參數值也回滾(env, monkeypatch):
    app, engine = env
    from app.modules.rules import repository

    def boom(*a, **k):
        raise RuntimeError("log 寫入失敗")

    c = client(app, "ops_manager", raise_server_exceptions=False)
    monkeypatch.setattr(repository, "insert_log", boom)
    res = c.put(f"{BASE}/reservation_window_days", json={"value": 7})
    assert res.status_code == 500
    assert value(engine, "reservation_window_days") == "14" and logs(engine) == []


# ---- 鎖列 ----
@pytest.mark.concurrency
def test_PUT先鎖列再讀舊值_old_value取鎖後的值(env):
    app, engine = env
    c = client(app, "ops_manager")
    holder = engine.connect()
    tx = holder.begin()
    holder.execute(text("SELECT 1 FROM rule_parameter WHERE param_key='reservation_window_days' FOR UPDATE"))
    result = {}
    t = threading.Thread(target=lambda: result.update(res=c.put(f"{BASE}/reservation_window_days", json={"value": 9})))
    t.start()
    time.sleep(0.8)
    blocked = t.is_alive()  # 鎖被占用時 PUT 必須等待
    holder.execute(text("UPDATE rule_parameter SET param_value='5' WHERE param_key='reservation_window_days'"))
    tx.commit()
    holder.close()
    t.join(10)
    assert blocked, "PUT 沒有等待列鎖"
    assert result["res"].status_code == 200
    (row,) = logs(engine)
    assert (row["old_value"], row["new_value"]) == ("5", "9")


@pytest.mark.concurrency
def test_同時修改log串成鏈(env):
    app, engine = env
    vals = [3, 4, 5, 6, 7, 8]
    clients = [client(app, "ops_manager") for _ in vals]
    ts = [threading.Thread(target=lambda c=c, v=v: c.put(f"{BASE}/suspension_days", json={"value": v})) for c, v in zip(clients, vals)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(20)
    rows = logs(engine)
    assert len(rows) == len(vals)
    assert rows[0]["old_value"] == "30"
    for prev, nxt in zip(rows, rows[1:]):
        assert nxt["old_value"] == prev["new_value"]
    assert value(engine, "suspension_days") == rows[-1]["new_value"]


# ---- 真實預約流程 ----
def venue_id(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM venue")).scalar_one()


def book(app, engine, hour, hours=1, day="2026-11-10"):
    return client(app, "m@x.com").post(
        "/api/v1/reservations",
        json={"venue_id": venue_id(engine), "start_at": f"{day}T{hour:02d}:00:00+08:00", "hours": hours},
    )


def test_AC7_改繳費期限_既有預約的payment_deadline不變(env):
    app, engine = env
    old = book(app, engine, 10)
    assert old.status_code == 201, old.text
    old_deadline = datetime.fromisoformat(old.json()["payment_deadline"])
    assert old_deadline == datetime(2026, 11, 6, 10, 0, tzinfo=TZ)  # 現在 + 24 小時
    assert put(app, "payment_deadline_hours", 6).status_code == 200
    new = book(app, engine, 12)
    assert new.status_code == 201
    assert datetime.fromisoformat(new.json()["payment_deadline"]) == datetime(2026, 11, 5, 16, 0, tzinfo=TZ)  # 現在 + 6 小時
    with engine.connect() as c:
        stored = c.execute(text("SELECT payment_deadline FROM reservation WHERE id=:i"), {"i": old.json()["id"]}).scalar_one()
    assert stored == old_deadline


def test_AC7_改預約窗口14改7_既有預約不受影響_新交易用新值(env):
    app, engine = env
    assert book(app, engine, 10, day="2026-11-17").status_code == 201  # 12 天後，窗口 14 內
    assert put(app, "reservation_window_days", 7).status_code == 200
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM reservation WHERE status='pending_payment'")).scalar_one() == 1
    res = book(app, engine, 11, day="2026-11-17")
    assert res.status_code == 422 and code(res) == "OUT_OF_WINDOW"
    assert book(app, engine, 11, day="2026-11-12").status_code == 201


def test_AC8_每日上限改3_已有2小時再預約1小時成功(env):
    app, engine = env
    day = "2026-11-10"
    first = book(app, engine, 8, hours=2, day=day)
    assert first.status_code == 201, first.text
    blocked = book(app, engine, 12, day=day)
    assert blocked.status_code == 422 and code(blocked) == "DAILY_CAP_EXCEEDED"  # 上限 2：第 3 小時被拒
    assert put(app, "reservation_daily_cap_hours", 3).status_code == 200
    assert book(app, engine, 12, day=day).status_code == 201
    again = book(app, engine, 14, day=day)
    assert again.status_code == 422 and code(again) == "DAILY_CAP_EXCEEDED"  # 已滿 3 小時
