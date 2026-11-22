"""Story 5.5：刷卡入場（POST /venues/{id}/entry-scan）。"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_ticket_types import PW, client, env, make  # noqa: F401  (env 為 fixture)

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)


def scan(c, venue_id, member_no):
    return c.post(f"/api/v1/venues/{venue_id}/entry-scan", json={"member_no": member_no})


def rows(engine, sql):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(sql)).mappings()]


def base(env, now=NOW):
    app, engine, ids = env
    app.state.clock = FixedClock(now)
    with engine.begin() as c:  # 場地開放時間改為 08:00–22:00
        c.execute(text("UPDATE venue SET open_time='08:00', close_time='22:00'"))
    make(client(app, "ops_manager"), ids)  # 一個票種供 member_ticket 的 FK 使用
    no = rows(engine, "SELECT member_no FROM member")[0]["member_no"]
    return app, engine, ids, no, client(app, "front_desk")


def give(engine, ids, *, venue="健身房", kind="punch_card", remaining=3, end=date(2026, 11, 5), status="active"):
    """直接建票（資料庫 CHECK 仍生效）。"""
    with engine.begin() as c:
        mid = c.execute(text("SELECT id FROM member")).scalar()
        tid = c.execute(text("SELECT id FROM ticket_type ORDER BY id LIMIT 1")).scalar()
        total = None if kind == "monthly" else (1 if kind == "single" else max(remaining or 1, 3))
        return c.execute(text(
            "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
            "status,amount_payable,created_at) VALUES (:m,:t,:v,:k,:tot,:r,:s,:e,:st,100,:now) RETURNING id"),
            {"m": mid, "t": tid, "v": ids[venue], "k": kind, "tot": total, "r": None if kind == "monthly" else remaining,
             "s": end - timedelta(days=30), "e": end, "st": status, "now": NOW}).scalar()


def jump(app, at):
    """時鐘前進後原登入工作階段會過期，重新登入並回傳新的櫃台 client。"""
    app.state.clock.set(at)
    return client(app, "front_desk")


def leave(engine):
    """以資料庫補上 exit_at 模擬離場（不依賴 Story 5.7）。"""
    with engine.begin() as c:
        c.execute(text("UPDATE entry SET exit_at = entry_at + interval '1 hour' WHERE exit_at IS NULL"))


def remaining(engine):
    return [r["remaining_uses"] for r in rows(engine, "SELECT remaining_uses FROM member_ticket ORDER BY id")]


@pytest.mark.rule("R3")
def test_計次卡入場_建entry並扣次(env):
    app, engine, ids, no, fd = base(env)
    tid = give(engine, ids, remaining=3)
    res = scan(fd, ids["健身房"], no)
    assert res.status_code == 201, res.text
    j = res.json()
    assert j["ticket"] == {"id": tid, "kind": "punch_card", "remaining_uses": 2, "end_date": "2026-11-05"}
    assert (j["member_no"], j["venue_name"], j["entry_at"]) == (no, "健身房", "2026-11-05T10:00:00+08:00")
    (e,) = rows(engine, "SELECT * FROM entry")
    assert e["exit_at"] is None and e["member_ticket_id"] == tid and e["venue_id"] == ids["健身房"]
    assert remaining(engine) == [2]


@pytest.mark.rule("R3")
def test_到期日隔天被拒_TICKET_EXPIRED(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3, end=date(2026, 11, 5))
    assert scan(fd, ids["健身房"], no).status_code == 201  # 到期日當天仍有效
    leave(engine)
    fd = jump(app, datetime(2026, 11, 6, 10, 0, tzinfo=TZ))
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (422, "TICKET_EXPIRED")
    assert len(rows(engine, "SELECT * FROM entry")) == 1


@pytest.mark.rule("R3")
def test_最後一次入場後用完_再刷TICKET_EXHAUSTED(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=1)
    assert scan(fd, ids["健身房"], no).json()["ticket"]["remaining_uses"] == 0
    leave(engine)
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (422, "TICKET_EXHAUSTED")


@pytest.mark.rule("R12")
def test_月票入場三次_remaining_uses維持NULL(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, kind="monthly", remaining=None)
    for _ in range(3):
        res = scan(fd, ids["健身房"], no)
        assert res.status_code == 201 and res.json()["ticket"]["remaining_uses"] is None
        leave(engine)
    assert remaining(engine) == [None]
    assert len(rows(engine, "SELECT * FROM entry")) == 3


def test_選票順序_月票_早到期計次卡_晚到期計次卡_單次票(env):
    app, engine, ids, no, fd = base(env)
    single = give(engine, ids, kind="single", remaining=1, end=date(2026, 12, 20))
    late = give(engine, ids, remaining=1, end=date(2026, 12, 10))
    early = give(engine, ids, remaining=1, end=date(2026, 12, 1))
    monthly = give(engine, ids, kind="monthly", remaining=None, end=date(2026, 11, 5))
    used = []
    for day in (5, 6, 6, 6):  # 11-05 月票有效；11-06 起月票已過期
        fd = jump(app, datetime(2026, 11, day, 10, 0, tzinfo=TZ))
        used.append(scan(fd, ids["健身房"], no).json()["ticket"]["id"])
        leave(engine)
    assert used == [monthly, early, late, single]
    assert scan(fd, ids["健身房"], no).json()["error"]["code"] == "TICKET_EXHAUSTED"  # 全部用完／過期後無票可用


def test_只有他場地的票_NO_VALID_TICKET_不扣次(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, venue="泳池", remaining=3)
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (422, "NO_VALID_TICKET")
    assert remaining(engine) == [3]
    assert rows(engine, "SELECT * FROM entry") == []


def test_只剩退費票_NO_VALID_TICKET(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3, status="refunded")
    assert scan(fd, ids["健身房"], no).json()["error"]["code"] == "NO_VALID_TICKET"


def test_全部失效_以最近失效的一張決定原因(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=0, end=date(2026, 12, 30))  # 用完、無入場紀錄 → 失效於建立時間（今天 10:00）
    give(engine, ids, remaining=3, end=date(2026, 11, 1))  # 過期，失效於 11-02 00:00（較早）
    assert scan(fd, ids["健身房"], no).json()["error"]["code"] == "TICKET_EXHAUSTED"
    fd = jump(app, datetime(2026, 11, 20, 10, 0, tzinfo=TZ))
    give(engine, ids, remaining=3, end=date(2026, 11, 19))  # 失效於 11-20 00:00，晚於用完那張
    assert scan(fd, ids["健身房"], no).json()["error"]["code"] == "TICKET_EXPIRED"


@pytest.mark.parametrize("hh,mm,ok", [(7, 59, False), (8, 0, True), (21, 59, True), (22, 0, False)])
def test_開放時間邊界(env, hh, mm, ok):
    app, engine, ids, no, fd = base(env, now=datetime(2026, 11, 5, hh, mm, tzinfo=TZ))
    give(engine, ids, remaining=3)
    res = scan(fd, ids["健身房"], no)
    if ok:
        assert res.status_code == 201
    else:
        err = res.json()["error"]
        assert (res.status_code, err["code"]) == (422, "VENUE_CLOSED")
        assert err["details"] == {"reason": "outside_hours", "open_time": "08:00", "close_time": "22:00"}
        assert rows(engine, "SELECT * FROM entry") == [] and remaining(engine) == [3]


@pytest.mark.parametrize("status", ["maintenance", "disabled"])
def test_場地非開放狀態_VENUE_CLOSED(env, status):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status=:s WHERE name='健身房'"), {"s": status})
    res = scan(fd, ids["健身房"], no)
    err = res.json()["error"]
    assert (res.status_code, err["code"], err["details"]["reason"]) == (422, "VENUE_CLOSED", status)
    assert remaining(engine) == [3] and rows(engine, "SELECT * FROM entry") == []


def test_已在場內_ALREADY_INSIDE_不扣次(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], no).status_code == 201
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (409, "ALREADY_INSIDE")
    assert remaining(engine) == [2] and len(rows(engine, "SELECT * FROM entry")) == 1


@pytest.mark.parametrize("why", ["用完", "過期"])
def test_已在場內且票已失效_仍回ALREADY_INSIDE_不回票券錯誤(env, why):
    """固定檢查順序「不在場內」先於「選票」：已在場內的會員不該被引導去買票。"""
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=1, end=date(2026, 11, 5))
    assert scan(fd, ids["健身房"], no).status_code == 201  # 入場後次數用完；沒有離場
    if why == "過期":
        fd = jump(app, datetime(2026, 11, 6, 10, 0, tzinfo=TZ))  # 隔天：票同時已過期
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (409, "ALREADY_INSIDE")
    assert remaining(engine) == [0] and len(rows(engine, "SELECT * FROM entry")) == 1


def test_票種下架且改價後有效票券仍可入場(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    tid = rows(engine, "SELECT id FROM ticket_type")[0]["id"]
    assert client(app, "ops_manager").patch(f"/api/v1/ticket-types/{tid}", json={"status": "inactive", "price": 1}).status_code == 200
    assert scan(fd, ids["健身房"], no).status_code == 201


def test_會員編號可帶空白與小寫(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], f"  {no.lower()} ").status_code == 201


@pytest.mark.parametrize("member,venue", [("M999999", "健身房"), (None, "不存在"), (None, "羽球場A")])
def test_會員或場地不存在或非入場制_404(env, member, venue):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    res = scan(fd, ids.get(venue, 99999), member or no)
    assert (res.status_code, res.json()["error"]["code"]) == (404, "NOT_FOUND")
    assert rows(engine, "SELECT * FROM entry") == [] and remaining(engine) == [3]


def test_建entry前拋錯_整筆回滾_不扣次(env, monkeypatch):
    app, engine, ids, no, _ = base(env)
    give(engine, ids, remaining=3)
    from app.modules.access import repository as repo

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(repo, "insert_entry", boom)
    fd = TestClient(app, raise_server_exceptions=False)
    assert fd.post("/api/v1/auth/staff/login", json={"username": "front_desk", "password": PW}).status_code == 200
    assert scan(fd, ids["健身房"], no).status_code == 500
    assert remaining(engine) == [3] and rows(engine, "SELECT * FROM entry") == []


@pytest.mark.parametrize("who", ["member", "coach", "ops_manager", "sys_admin", "guest"])
def test_非櫃台身分一律被拒(env, who):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    res = scan(client(app, who), ids["健身房"], no)
    assert res.status_code == (401 if who == "guest" else 403)
    assert rows(engine, "SELECT * FROM entry") == [] and remaining(engine) == [3]


@pytest.mark.rule("R7")
def test_停權中仍可刷卡入場_R7_Story7_2(env):
    """R7：停權只限制預約與報名；刷卡入場不檢查停權。"""
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    with engine.begin() as c:
        m = c.execute(text("SELECT id FROM member")).scalar_one()
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": m, "n": NOW},
        )
    assert scan(fd, ids["健身房"], no).status_code == 201
