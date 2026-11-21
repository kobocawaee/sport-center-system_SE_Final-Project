"""Story 5.4：櫃台售票（POST /counter/tickets、GET /counter/tickets/quote）。"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_ticket_types import PW, client, env, make  # noqa: F401  (env 為 fixture)

pytestmark = pytest.mark.integration
SELL = "/api/v1/counter/tickets"
QUOTE = "/api/v1/counter/tickets/quote"
PAY = "/api/v1/payments"
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)


def _rows(engine, table):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(f"SELECT * FROM {table} ORDER BY id")).mappings()]


def _sell(c, member_no, tid, key="K1"):
    return c.post(SELL, json={"member_no": member_no, "ticket_type_id": tid}, headers={"Idempotency-Key": key})


def _setup(env, **over):
    app, engine, ids = env
    app.state.clock = FixedClock(NOW)
    tt = make(client(app, "ops_manager"), ids, **over)
    with engine.connect() as c:
        member_no = c.execute(text("SELECT member_no FROM member")).scalar()
    return app, engine, ids, tt, member_no, client(app, "front_desk")


def _set_category(engine, category):
    with engine.begin() as c:
        c.execute(text("UPDATE member SET category=:c"), {"c": category})


def test_長者買計次卡_建票屬於該會員_帳本記經手員工(env):
    app, engine, ids, tt, no, fd = _setup(env)
    _set_category(engine, "senior")
    res = _sell(fd, no, tt["id"])
    assert res.status_code == 200, res.text
    assert res.json()["amount"] == 500 and res.json()["member_no"] == no and res.json()["item_name"] == tt["name"]
    (t,) = _rows(engine, "member_ticket")
    (m,) = _rows(engine, "member")
    assert (t["member_id"], t["total_uses"], t["remaining_uses"], t["amount_payable"], t["status"]) == (m["id"], 10, 10, 500, "active")
    assert (t["start_date"], t["end_date"]) == (date(2026, 11, 5), date(2027, 2, 2))
    (p,) = _rows(engine, "payment")
    (staff,) = [r for r in _rows(engine, "staff") if r["role"] == "front_desk"]
    assert (p["amount"], p["method"], p["staff_id"], p["member_id"], p["source_id"]) == (500, "counter", staff["id"], m["id"], t["id"])
    assert p["created_at"] is not None and res.json()["payment_id"] == p["id"]


@pytest.mark.parametrize("category,price,expected", [
    ("general", 1000, 1000), ("senior", 1000, 500), ("disabled", 1000, 500), ("local_resident", 999, 799),
])
@pytest.mark.rule("R11")
def test_quote_櫃台與線上實付三者一致(env, category, price, expected):
    app, engine, ids, tt, no, fd = _setup(env, price=price)
    _set_category(engine, category)
    q = fd.get(QUOTE, params={"member_no": no, "ticket_type_id": tt["id"]})
    assert q.status_code == 200, q.text
    assert q.json()["amount"] == expected and q.json()["member_category"] == category
    assert (q.json()["member_no"], q.json()["item_name"], q.json()["ticket_type_id"]) == (no, tt["name"], tt["id"])
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []  # quote 零寫入
    assert _sell(fd, no, tt["id"]).json()["amount"] == expected
    online = client(app, "member").post(
        PAY, json={"source_type": "member_ticket", "target": tt["id"], "outcome": "success"}, headers={"Idempotency-Key": "ON"})
    assert online.json()["amount"] == expected
    assert [p["amount"] for p in _rows(engine, "payment")] == [expected, expected]
    assert [t["amount_payable"] for t in _rows(engine, "member_ticket")] == [expected, expected]


def test_會員編號可帶空白與小寫(env):
    app, engine, ids, tt, no, fd = _setup(env)
    assert _sell(fd, f"  {no.lower()} ", tt["id"]).status_code == 200


@pytest.mark.parametrize("call", ["quote", "sell"])
def test_會員不存在_404且無寫入(env, call):
    app, engine, ids, tt, _, fd = _setup(env)
    res = fd.get(QUOTE, params={"member_no": "M999999", "ticket_type_id": tt["id"]}) if call == "quote" else _sell(fd, "M999999", tt["id"])
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


def test_下架票種_422_不存在票種_404_皆無寫入(env):
    app, engine, ids, tt, no, fd = _setup(env)
    assert client(app, "ops_manager").patch(f"/api/v1/ticket-types/{tt['id']}", json={"status": "inactive"}).status_code == 200
    for res in (fd.get(QUOTE, params={"member_no": no, "ticket_type_id": tt["id"]}), _sell(fd, no, tt["id"])):
        assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_TYPE_UNAVAILABLE"
    assert _sell(fd, no, 999999).status_code == 404
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


@pytest.mark.parametrize("status", ["maintenance", "disabled"])
def test_場地非開放_線上購票_櫃台報價與售票皆422_恢復開放後可買(env, status):
    """Story 6.4 AC11：場地維修中／停用時票種仍上架，但不能買；不自動下架，恢復開放後直接可賣。"""
    app, engine, ids, tt, no, fd = _setup(env)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status=:s WHERE id=:v"), {"s": status, "v": ids["健身房"]})
    member = client(app, "member")
    calls = [
        fd.get(QUOTE, params={"member_no": no, "ticket_type_id": tt["id"]}),
        _sell(fd, no, tt["id"]),
        member.get("/api/v1/payments/preview", params={"source_type": "member_ticket", "target": tt["id"]}),
        member.post(PAY, json={"source_type": "member_ticket", "target": tt["id"], "outcome": "success"},
                    headers={"Idempotency-Key": "V1"}),
    ]
    for res in calls:
        assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_VENUE_UNAVAILABLE", res.text
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []
    with engine.connect() as c:  # 票種沒有被自動下架
        assert c.execute(text("SELECT status FROM ticket_type WHERE id=:i"), {"i": tt["id"]}).scalar_one() == "active"
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status='open' WHERE id=:v"), {"v": ids["健身房"]})
    assert fd.get(QUOTE, params={"member_no": no, "ticket_type_id": tt["id"]}).status_code == 200
    assert _sell(fd, no, tt["id"], key="K2").status_code == 200
    assert len(_rows(engine, "member_ticket")) == 1


def test_同key重送_只有一張票一筆付款_回放同一筆(env):
    app, engine, ids, tt, no, fd = _setup(env)
    first, second = _sell(fd, no, tt["id"]), _sell(fd, no, tt["id"])
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert len(_rows(engine, "member_ticket")) == 1 and len(_rows(engine, "payment")) == 1


def test_同key不同票種_409(env):
    app, engine, ids, tt, no, fd = _setup(env)
    other = make(client(app, "ops_manager"), ids, name="月票", kind="monthly", uses=None, valid_days=30, price=900)
    assert _sell(fd, no, tt["id"]).status_code == 200
    res = _sell(fd, no, other["id"])
    assert res.status_code == 409 and res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(_rows(engine, "member_ticket")) == 1


def test_不同key視為另一次售票(env):
    app, engine, ids, tt, no, fd = _setup(env)
    assert _sell(fd, no, tt["id"], key="A").status_code == 200
    assert _sell(fd, no, tt["id"], key="B").status_code == 200
    assert len(_rows(engine, "member_ticket")) == 2


def test_缺或空白key_400_無寫入(env):
    app, engine, ids, tt, no, fd = _setup(env)
    res = fd.post(SELL, json={"member_no": no, "ticket_type_id": tt["id"]})
    assert res.status_code == 400 and res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert _sell(fd, no, tt["id"], key="  ").status_code == 400
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


@pytest.mark.parametrize("who,status", [
    ("member", 403), ("coach", 403), ("ops_manager", 403), ("sys_admin", 403), ("guest", 401),
])
def test_無權者被拒_不回資料(env, who, status):
    app, engine, ids, tt, no, _ = _setup(env)
    c = client(app, who)
    for res in (_sell(c, no, tt["id"]), c.get(QUOTE, params={"member_no": no, "ticket_type_id": tt["id"]})):
        assert res.status_code == status
        assert "member_name" not in res.text and "amount" not in res.text
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


def test_寫入payment前例外_票券一併回滾(env, monkeypatch):
    app, engine, ids, tt, no, _ = _setup(env)
    from fastapi.testclient import TestClient

    from app.modules.payments import repository

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(repository, "insert_payment", boom)
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/api/v1/auth/staff/login", json={"username": "front_desk", "password": PW}).status_code == 200
    assert _sell(c, no, tt["id"]).status_code == 500
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


def test_apply_paid鎖後重驗上架狀態_prepare後被下架_422且無寫入(env, monkeypatch):
    from app.modules.access import payable

    app, engine, ids, tt, no, fd = _setup(env)
    real = payable.repo.get_ticket_type
    calls = []

    def flip_inactive_on_second_read(session, ticket_type_id, **kw):
        row = real(session, ticket_type_id, **kw)
        calls.append(kw.get("for_update", False))
        return row if len(calls) == 1 else {**row, "status": "inactive"}

    monkeypatch.setattr(payable.repo, "get_ticket_type", flip_inactive_on_second_read)
    res = _sell(fd, no, tt["id"])
    assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_TYPE_UNAVAILABLE"
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


def test_apply_paid鎖後重驗場地狀態_prepare後場地被停用_422且無寫入(env, monkeypatch):
    """Story 6.4 AC11：prepare 通過後、apply_paid 開始前場地被停用，apply_paid 自己的檢查也要擋下。"""
    from app.modules.access import payable

    app, engine, ids, tt, no, fd = _setup(env)
    real = payable.MemberTicketSource.apply_paid

    def close_then_apply(self, uow, payer, target, method):
        with engine.begin() as c:  # 另一個連線：場地剛好被改為維修中（場地列不被本交易鎖住）
            c.execute(text("UPDATE venue SET status='maintenance' WHERE id=:v"), {"v": ids["健身房"]})
        return real(self, uow, payer, target, method)

    monkeypatch.setattr(payable.MemberTicketSource, "apply_paid", close_then_apply)
    member = client(app, "member")
    res = member.post(PAY, json={"source_type": "member_ticket", "target": tt["id"], "outcome": "success"},
                      headers={"Idempotency-Key": "V2"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_VENUE_UNAVAILABLE", res.text
    assert _rows(engine, "member_ticket") == [] and _rows(engine, "payment") == []


def test_target型別與付款者不符_FORBIDDEN(env):
    """員工帶 int、會員帶 CounterTarget 都不可（直接呼叫來源，不經路由）。"""
    from app.modules.access.payable import CounterTarget, MemberTicketSource
    from app.platform.auth import Principal
    from app.platform.errors import DomainError

    src = MemberTicketSource()
    for payer, target in [(Principal(kind="staff", id=1, role="front_desk"), 1), (Principal(kind="member", id=1, role="member"), CounterTarget(1, 1))]:
        with pytest.raises(DomainError) as e:
            src.prepare(None, payer, target)
        assert e.value.code == "FORBIDDEN"
