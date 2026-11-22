"""Story 5.3：會員線上購買票券（PayableSource member_ticket，經 POST /payments）。"""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_ticket_types import PW, client, env, make  # noqa: F401  (env 為 fixture)

pytestmark = pytest.mark.integration
PAY = "/api/v1/payments"
PREVIEW = "/api/v1/payments/preview"
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)


def _pay(c, tid, outcome="success", key="K1"):
    return c.post(PAY, json={"source_type": "member_ticket", "target": tid, "outcome": outcome},
                  headers={"Idempotency-Key": key})


def _tickets(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM member_ticket ORDER BY id")).mappings()]


def _payments(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM payment ORDER BY id")).mappings()]


def _setup(env, **over):
    app, engine, ids = env
    app.state.clock = FixedClock(NOW)
    tt = make(client(app, "ops_manager"), ids, **over)
    return app, engine, ids, tt, client(app, "member")


def test_計次卡購買_建票並寫帳本(env):
    app, engine, ids, tt, m = _setup(env)
    res = _pay(m, tt["id"])
    assert res.status_code == 200, res.text
    assert res.json()["result"] == "paid" and res.json()["amount"] == 1000 and res.json()["item_name"] == tt["name"]
    (t,) = _tickets(engine)
    assert (t["total_uses"], t["remaining_uses"], t["kind"], t["venue_id"], t["status"]) == (10, 10, "punch_card", ids["健身房"], "active")
    assert (t["start_date"], t["end_date"], t["amount_payable"]) == (date(2026, 11, 5), date(2027, 2, 2), 1000)
    (p,) = _payments(engine)
    assert (p["amount"], p["source_type"], p["source_id"], p["method"], p["staff_id"]) == (1000, "member_ticket", t["id"], "online_sim", None)


@pytest.mark.parametrize("category,price,expected", [
    ("general", 1000, 1000), ("senior", 1000, 500), ("disabled", 1000, 500), ("local_resident", 999, 799),
])
@pytest.mark.rule("R11")
def test_身分別折扣(env, category, price, expected):
    app, engine, ids, tt, m = _setup(env, price=price)
    with engine.begin() as c:
        c.execute(text("UPDATE member SET category=:c"), {"c": category})
    assert client(app, "member").get(PREVIEW, params={"source_type": "member_ticket", "target": tt["id"]}).json()["amount"] == expected
    assert _pay(client(app, "member"), tt["id"]).json()["amount"] == expected
    assert _tickets(engine)[0]["amount_payable"] == expected and _payments(engine)[0]["amount"] == expected


def test_單次票與月票的次數與到期日(env):
    app, engine, ids, _, m = _setup(env)
    om = client(app, "ops_manager")
    single = make(om, ids, name="單次", kind="single", uses=None, valid_days=1, price=100)
    monthly = make(om, ids, name="月票", kind="monthly", uses=None, valid_days=30, price=900)
    assert _pay(m, single["id"], key="A").status_code == 200
    assert _pay(m, monthly["id"], key="B").status_code == 200
    s, mo = _tickets(engine)
    assert (s["kind"], s["total_uses"], s["remaining_uses"], s["end_date"]) == ("single", 1, 1, s["start_date"])
    assert (mo["kind"], mo["total_uses"], mo["remaining_uses"], mo["end_date"]) == ("monthly", None, None, date(2026, 12, 4))


def test_購買日以台北日期計(env):
    app, engine, ids, tt, m = _setup(env)
    app.state.clock = FixedClock(datetime(2026, 11, 4, 17, 0, tzinfo=timezone.utc))  # 台北 11-05 01:00
    assert _pay(m, tt["id"]).status_code == 200
    assert _tickets(engine)[0]["start_date"] == date(2026, 11, 5)


def test_付款失敗_不建票不寫帳(env):
    app, engine, ids, tt, m = _setup(env)
    res = _pay(m, tt["id"], outcome="failure")
    assert res.status_code == 200 and res.json()["result"] == "failed" and res.json()["amount"] == 1000
    assert _tickets(engine) == [] and _payments(engine) == []


def test_同key重送_只有一張票一筆付款_並回放(env):
    app, engine, ids, tt, m = _setup(env)
    first = _pay(m, tt["id"]).json()
    second = _pay(m, tt["id"])
    assert second.status_code == 200 and second.json() == first
    assert len(_tickets(engine)) == 1 and len(_payments(engine)) == 1


def test_同key不同票種_409(env):
    app, engine, ids, tt, m = _setup(env)
    other = make(client(app, "ops_manager"), ids, name="另一種")
    assert _pay(m, tt["id"]).status_code == 200
    res = _pay(m, other["id"])
    assert res.status_code == 409 and res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(_tickets(engine)) == 1


def test_不同key視為另一次購買(env):
    app, engine, ids, tt, m = _setup(env)
    assert _pay(m, tt["id"], key="A").status_code == 200
    assert _pay(m, tt["id"], key="B").status_code == 200
    assert len(_tickets(engine)) == 2 and len(_payments(engine)) == 2


def test_下架票種_preview與付款皆422_無寫入(env):
    app, engine, ids, tt, m = _setup(env)
    assert client(app, "ops_manager").patch(f"/api/v1/ticket-types/{tt['id']}", json={"status": "inactive"}).status_code == 200
    r = m.get(PREVIEW, params={"source_type": "member_ticket", "target": tt["id"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "TICKET_TYPE_UNAVAILABLE"
    for outcome in ("success", "failure"):
        res = _pay(m, tt["id"], outcome=outcome)
        assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_TYPE_UNAVAILABLE"
    assert _tickets(engine) == [] and _payments(engine) == []


def test_不存在的票種_404(env):
    app, _, _, _, m = _setup(env)
    assert _pay(m, 99999).status_code == 404


def test_購買後改價與改折扣_舊票金額不變_新購買用新價(env):
    app, engine, ids, tt, m = _setup(env)
    with engine.begin() as c:
        c.execute(text("UPDATE member SET category='senior'"))
    assert _pay(m, tt["id"], key="A").status_code == 200
    assert client(app, "ops_manager").patch(f"/api/v1/ticket-types/{tt['id']}", json={"price": 2000}).status_code == 200
    try:
        with engine.begin() as c:  # category_discount 不會被清表，用完要刪，免得影響其他測試
            c.execute(text("INSERT INTO category_discount(category, rate, effective_date) VALUES ('senior', 0.60, '2026-11-05')"))
        # 已買的票與帳本都維持購買當下的金額
        assert [t["amount_payable"] for t in _tickets(engine)] == [500]
        assert [p["amount"] for p in _payments(engine)] == [500]
        # 新價格與新折扣確實生效：2000 × 0.60 = 1200，且 preview、帳本、票券三者一致
        assert m.get(PREVIEW, params={"source_type": "member_ticket", "target": tt["id"]}).json()["amount"] == 1200
        assert _pay(m, tt["id"], key="B").json()["amount"] == 1200
        assert [t["amount_payable"] for t in _tickets(engine)] == [500, 1200]
        assert [p["amount"] for p in _payments(engine)] == [500, 1200]
    finally:
        with engine.begin() as c:
            c.execute(text("DELETE FROM category_discount WHERE category = 'senior' AND rate = 0.60 AND effective_date = '2026-11-05'"))


def test_讀價到建票之間票種被鎖_改價被擋_票券與帳本金額一致(env, monkeypatch):
    """prepare 讀價時就鎖住 member → ticket_type，直到交易結束；另一條連線改價必須等待。"""
    from sqlalchemy.exc import OperationalError

    from app.modules.access import payable

    app, engine, ids, tt, m = _setup(env)
    real_prepare = payable.MemberTicketSource.prepare
    seen = {}

    def prepare_then_try_reprice(self, uow, payer, target):
        prepared = real_prepare(self, uow, payer, target)
        try:
            with engine.begin() as c:
                c.execute(text("SET LOCAL lock_timeout = '300ms'"))
                c.execute(text("UPDATE ticket_type SET price = 2000 WHERE id = :i"), {"i": target})
            seen["blocked"] = False
        except OperationalError:
            seen["blocked"] = True
        return prepared

    monkeypatch.setattr(payable.MemberTicketSource, "prepare", prepare_then_try_reprice)
    assert _pay(m, tt["id"]).status_code == 200
    assert seen["blocked"] is True
    (t,), (p,) = _tickets(engine), _payments(engine)
    assert t["amount_payable"] == p["amount"] == 1000


def test_apply_paid鎖後重驗上架狀態_prepare後被下架_422且無寫入(env, monkeypatch):
    from app.modules.access import payable

    app, engine, ids, tt, m = _setup(env)
    real = payable.repo.get_ticket_type
    calls = []

    def flip_inactive_on_second_read(session, ticket_type_id, **kw):
        row = real(session, ticket_type_id, **kw)
        calls.append(kw.get("for_update", False))
        return row if len(calls) == 1 else {**row, "status": "inactive"}  # prepare 看到上架、apply_paid 看到下架

    monkeypatch.setattr(payable.repo, "get_ticket_type", flip_inactive_on_second_read)
    res = _pay(m, tt["id"])
    assert res.status_code == 422 and res.json()["error"]["code"] == "TICKET_TYPE_UNAVAILABLE"
    assert calls == [True, True]  # 兩次都是 FOR UPDATE 讀
    assert _tickets(engine) == [] and _payments(engine) == []


def test_寫入payment前例外_票券一併回滾(env, monkeypatch):
    app, engine, ids, tt, _ = _setup(env)
    from fastapi.testclient import TestClient

    from app.modules.payments import repository

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(repository, "insert_payment", boom)
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/api/v1/auth/member/login", json={"email": "m@x.com", "password": PW}).status_code == 200
    assert _pay(c, tt["id"]).status_code == 500
    assert _tickets(engine) == [] and _payments(engine) == []


def test_員工與訪客不能經付款端點購買(env):
    app, engine, ids, tt, _ = _setup(env)
    assert _pay(client(app, "front_desk"), tt["id"]).status_code == 403
    assert _pay(client(app, "guest"), tt["id"]).status_code == 401
    assert _tickets(engine) == [] and _payments(engine) == []


def test_員工與訪客不能預覽會員票券價格(env):
    app, engine, ids, tt, _ = _setup(env)
    params = {"source_type": "member_ticket", "target": tt["id"]}
    assert client(app, "front_desk").get(PREVIEW, params=params).status_code == 403
    assert client(app, "guest").get(PREVIEW, params=params).status_code == 401


@pytest.mark.rule("R7")
def test_停權中仍可購買票券_R7_Story7_2(env):
    """R7：停權只限制預約與報名；購買票券不檢查停權。"""
    app, engine, ids, tt, m = _setup(env)
    with engine.begin() as c:
        mem = c.execute(text("SELECT id FROM member WHERE email='m@x.com'")).scalar_one()
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": mem, "n": NOW},
        )
    res = _pay(m, tt["id"])
    assert res.status_code == 200 and res.json()["result"] == "paid", res.text
    assert len(_tickets(engine)) == 1
