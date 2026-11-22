"""Story 4.7：場地預約的 PayableSource，經 POST /payments 付款並確認。"""
from datetime import timedelta

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    NOW, at, book, client, code, env, mid, seed_reservation, vid,
)

pytestmark = pytest.mark.integration
PAY = "/api/v1/payments"


def _create(app, engine, who="m@x.com", **kw):
    res = book(app, engine, who=who, **kw)
    assert res.status_code == 201, res.text
    return res.json()


def _pay(app, who, rid, outcome="success", key="K1"):
    return client(app, who).post(
        PAY, json={"source_type": "reservation", "target": rid, "outcome": outcome}, headers={"Idempotency-Key": key}
    )


def _state(engine, rid):
    with engine.connect() as c:
        status = c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()
        pays = c.execute(text("SELECT amount, source_type, source_id FROM payment")).all()
    return status, pays


def test_期限前付款成功_確認並寫帳本(env):
    app, engine = env
    r = _create(app, engine, hours=2)  # 期限 11-05 14:00
    app.state.clock = FixedClock(at("2026-11-05", 13, 59))
    res = _pay(app, "m@x.com", r["id"])
    assert res.status_code == 200, res.text
    assert res.json()["amount"] == 400 and res.json()["item_name"] == "羽球場A 11/05 14:00–16:00"
    status, pays = _state(engine, r["id"])
    assert status == "confirmed" and [tuple(p) for p in pays] == [(400, "reservation", r["id"])]


@pytest.mark.rule("R16")
def test_剛好到期視為逾期(env):
    app, engine = env
    r = _create(app, engine, hours=2)
    app.state.clock = FixedClock(at("2026-11-05", 14, 0))
    res = _pay(app, "m@x.com", r["id"])
    assert res.status_code == 422 and code(res) == "PAYMENT_DEADLINE_PASSED"
    assert _state(engine, r["id"]) == ("pending_payment", [])


def test_付款失敗_維持待繳費_可再付(env):
    app, engine = env
    r = _create(app, engine)
    res = _pay(app, "m@x.com", r["id"], outcome="failure")
    assert res.status_code == 200 and res.json()["result"] == "failed"
    assert _state(engine, r["id"]) == ("pending_payment", [])
    assert _pay(app, "m@x.com", r["id"], key="K2").status_code == 200
    assert _state(engine, r["id"])[0] == "confirmed"


def test_已確認再付_409(env):
    app, engine = env
    r = _create(app, engine)
    assert _pay(app, "m@x.com", r["id"]).status_code == 200
    res = _pay(app, "m@x.com", r["id"], key="K2")
    assert res.status_code == 409 and code(res) == "ALREADY_PAID"
    assert len(_state(engine, r["id"])[1]) == 1


@pytest.mark.parametrize("status", ["in_use", "completed", "no_show"])
def test_已使用或完成的預約再付_409(env, status):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-06", 10, status=status)
    with engine.connect() as c:
        rid = c.execute(text("SELECT id FROM reservation")).scalar_one()
    res = _pay(app, "m@x.com", rid)
    assert res.status_code == 409 and code(res) == "ALREADY_PAID"
    assert _state(engine, rid) == (status, [])


def test_已取消_422_無付款(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-06", 10, status="cancelled", reason="payment_timeout")
    with engine.connect() as c:
        rid = c.execute(text("SELECT id FROM reservation")).scalar_one()
    res = _pay(app, "m@x.com", rid)
    assert res.status_code == 422 and code(res) == "RESERVATION_NOT_PAYABLE"
    assert _state(engine, rid) == ("cancelled", [])


def test_他人預約_404_查無_404(env):
    app, engine = env
    r = _create(app, engine)
    res = _pay(app, "o@x.com", r["id"])
    assert res.status_code == 404
    assert _pay(app, "m@x.com", r["id"] + 999, key="K9").status_code == 404
    assert client(app, "o@x.com").get("/api/v1/payments/preview", params={"source_type": "reservation", "target": r["id"]}).status_code == 404
    assert _state(engine, r["id"]) == ("pending_payment", [])


def test_折扣事後調整_仍收建立時金額(env):
    app, engine = env
    r = _create(app, engine, hours=1)
    try:
        with engine.begin() as c:  # category_discount 不會被 truncate，測完須清掉
            c.execute(text("INSERT INTO category_discount (category, rate, effective_date) VALUES ('general', 0.50, '2026-11-05')"))
        res = _pay(app, "m@x.com", r["id"])
    finally:
        with engine.begin() as c:
            c.execute(text("DELETE FROM category_discount WHERE effective_date = '2026-11-05'"))
    assert res.status_code == 200 and res.json()["amount"] == r["amount_payable"]


def test_preview_唯讀_顯示金額與項目(env):
    app, engine = env
    r = _create(app, engine)
    res = client(app, "m@x.com").get("/api/v1/payments/preview", params={"source_type": "reservation", "target": r["id"]})
    assert res.status_code == 200 and res.json()["amount"] == r["amount_payable"]
    assert _state(engine, r["id"]) == ("pending_payment", [])
