"""Story 8.5：取消報名（POST /enrollments/{id}/cancel）、課程退款界線、apply_refunded 防線。"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.modules.courses.payable import EnrollmentSource
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.uow import open_uow
from tests.integration.test_courses import add_session, client, env  # noqa: F401
from tests.integration.test_enrollment import (  # noqa: F401
    NOW, TZ, add_member, login, rows, seed_enrollment, setup,
)

pytestmark = pytest.mark.integration
ENROLL = "/api/v1/enrollments"
START_AT = datetime(2026, 11, 8, 10, 0, tzinfo=TZ)  # setup 預設場次開始


def cancel(c, eid):
    return c.post(f"{ENROLL}/{eid}/cancel")


def me(engine):
    return rows(engine, "SELECT id FROM member WHERE email='m@x.com'")[0]["id"]


def seed_paid(engine, sid, member_id, amount=400):
    eid = seed_enrollment(engine, member_id, sid, "enrolled", amount)
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                 "VALUES (:m,'enrollment',:i,:a,'payment','online_sim',:k,now())"),
            {"m": member_id, "i": eid, "a": amount, "k": f"seed-{eid}"},
        )
    return eid


def status_of(engine, eid):
    return rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=eid)[0]["status"]


def refunds(engine):
    return rows(engine, "SELECT source_id, amount, member_id FROM payment WHERE type='refund'")


@pytest.mark.rule("R6")
def test_剛好24小時_全額退款(env):
    app, engine, *_, sid, m = setup(env)
    app.state.clock = FixedClock(START_AT - timedelta(hours=24))
    m = login(app, "m@x.com")  # 改時鐘後需重新登入（工作階段依時鐘過期）
    eid = seed_paid(engine, sid, me(engine))
    res = cancel(m, eid)
    assert res.status_code == 200, res.text
    assert res.json() == {"id": eid, "status": "cancelled", "refund_amount": 400}
    assert status_of(engine, eid) == "cancelled"
    assert [(r["source_id"], r["amount"], r["member_id"]) for r in refunds(engine)] == [(eid, 400, me(engine))]


@pytest.mark.rule("R6")
def test_差1秒_取消成功但無退款(env):
    app, engine, *_, sid, m = setup(env)
    app.state.clock = FixedClock(START_AT - timedelta(hours=24) + timedelta(seconds=1))
    m = login(app, "m@x.com")  # 改時鐘後需重新登入（工作階段依時鐘過期）
    eid = seed_paid(engine, sid, me(engine))
    res = cancel(m, eid)
    assert res.status_code == 200 and res.json()["refund_amount"] == 0
    assert status_of(engine, eid) == "cancelled" and refunds(engine) == []


@pytest.mark.parametrize("amount", [0, None])
def test_已報名但應付金額為0或NULL_取消成功_不退款(env, amount):
    app, engine, *_, sid, m = setup(env)
    app.state.clock = FixedClock(START_AT - timedelta(days=3))  # 遠早於 24 小時線
    m = login(app, "m@x.com")  # 改時鐘後需重新登入（工作階段依時鐘過期）
    eid = seed_enrollment(engine, me(engine), sid, "enrolled", amount)
    res = cancel(m, eid)
    assert res.status_code == 200, res.text
    assert res.json() == {"id": eid, "status": "cancelled", "refund_amount": 0}
    assert status_of(engine, eid) == "cancelled" and refunds(engine) == []


@pytest.mark.rule("R6")
def test_參數改48小時_界線隨之改變(env):
    app, engine, *_, sid, m = setup(env)
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='48' WHERE param_key='session_cancel_refund_hours_before'"))
    try:
        app.state.clock = FixedClock(START_AT - timedelta(hours=30))  # 24 小時規則會退，48 小時規則不退
        m = login(app, "m@x.com")
        eid = seed_paid(engine, sid, me(engine))
        assert cancel(m, eid).json()["refund_amount"] == 0
    finally:
        with engine.begin() as c:  # 規則參數不會隨測試重置，務必還原
            c.execute(text("UPDATE rule_parameter SET param_value='24' WHERE param_key='session_cancel_refund_hours_before'"))


@pytest.mark.parametrize("delta", [timedelta(0), timedelta(minutes=1)])
def test_場次已開始_422_狀態不變(env, delta):
    app, engine, *_, sid, m = setup(env)
    app.state.clock = FixedClock(START_AT + delta)
    m = login(app, "m@x.com")  # 改時鐘後需重新登入（工作階段依時鐘過期）
    eid = seed_paid(engine, sid, me(engine))
    res = cancel(m, eid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "SESSION_STARTED"
    assert status_of(engine, eid) == "enrolled" and refunds(engine) == []


@pytest.mark.rule("R5")
def test_候補中取消_無退款_其餘順位前移(env):
    app, engine, *_, sid, m = setup(env)
    other = add_member(engine, "o@x.com")
    first = seed_enrollment(engine, me(engine), sid, "waitlisted", None)
    second = seed_enrollment(engine, other, sid, "waitlisted", None)
    other_client = login(app, "o@x.com")
    assert other_client.get("/api/v1/sessions").json()[0]["my_waitlist_position"] == 2
    res = cancel(m, first)
    assert res.status_code == 200 and res.json()["refund_amount"] == 0
    assert status_of(engine, first) == "cancelled" and status_of(engine, second) == "waitlisted"
    assert refunds(engine) == []
    assert other_client.get("/api/v1/sessions").json()[0]["my_waitlist_position"] == 1


def test_待繳費取消_無退款(env):
    app, engine, *_, sid, m = setup(env)
    eid = seed_enrollment(engine, me(engine), sid, "pending_payment", 400)
    res = cancel(m, eid)
    assert res.status_code == 200 and res.json()["refund_amount"] == 0
    assert status_of(engine, eid) == "cancelled" and refunds(engine) == []


@pytest.mark.parametrize("status", ["cancelled", "attended", "absent"])
def test_不可取消的狀態_422(env, status):
    app, engine, *_, sid, m = setup(env)
    eid = seed_enrollment(engine, me(engine), sid, status)
    res = cancel(m, eid)
    assert res.status_code == 422 and res.json()["error"]["code"] == "ENROLLMENT_NOT_CANCELLABLE"
    assert status_of(engine, eid) == status


def test_attended且場次已開始_回ENROLLMENT_NOT_CANCELLABLE而非SESSION_STARTED(env):
    app, engine, *_, sid, m = setup(env)
    app.state.clock = FixedClock(START_AT + timedelta(hours=1))
    m = login(app, "m@x.com")  # 改時鐘後需重新登入（工作階段依時鐘過期）
    eid = seed_enrollment(engine, me(engine), sid, "attended")
    assert cancel(m, eid).json()["error"]["code"] == "ENROLLMENT_NOT_CANCELLABLE"


def test_重送_只退一次(env):
    app, engine, *_, sid, m = setup(env)
    eid = seed_paid(engine, sid, me(engine))
    assert cancel(m, eid).status_code == 200
    again = cancel(m, eid)
    assert again.status_code == 422 and again.json()["error"]["code"] == "ENROLLMENT_NOT_CANCELLABLE"
    assert len(refunds(engine)) == 1


def test_他人的報名_404_員工403_訪客401(env):
    app, engine, *_, sid, m = setup(env)
    other = add_member(engine, "o@x.com")
    eid = seed_paid(engine, sid, other)
    assert cancel(m, eid).status_code == 404
    assert status_of(engine, eid) == "enrolled"
    assert cancel(m, 999999).status_code == 404
    for who, code in (("ops_manager", 403), ("guest", 401)):
        assert cancel(client(app, who), eid).status_code == code, who


def test_停權中仍可取消並退款(env):
    app, engine, *_, sid, m = setup(env)
    mem = me(engine)
    eid = seed_paid(engine, sid, mem)
    with engine.begin() as c:
        c.execute(
            text("WITH v AS (INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',1,'no_show',:n) RETURNING id) "
                 "INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) SELECT :m,'2026-11-01','2026-11-30',:n,id FROM v"),
            {"m": mem, "n": NOW},
        )
    res = cancel(m, eid)
    assert res.status_code == 200 and res.json()["refund_amount"] == 400


def test_退款失敗_整筆回滾_報名維持(env, monkeypatch):
    from app.modules.courses import service

    app, engine, *_, sid, m = setup(env)
    eid = seed_paid(engine, sid, me(engine))

    def boom(*a, **k):
        raise DomainError("NO_PAYMENT_TO_REFUND")

    monkeypatch.setattr(service.payments, "refund", boom)
    assert cancel(m, eid).status_code == 422
    assert status_of(engine, eid) == "enrolled"


def test_apply_refunded防線_報名未取消時拒絕(env):
    app, engine, *_, sid, m = setup(env)
    eid = seed_paid(engine, sid, me(engine))
    with open_uow(app.state.engine, app.state.clock) as uow:
        with pytest.raises(DomainError) as ei:
            EnrollmentSource().apply_refunded(uow, eid, 400)
        assert ei.value.code == "ENROLLMENT_NOT_CANCELLABLE"
        with pytest.raises(DomainError) as ei:
            EnrollmentSource().apply_refunded(uow, 999999, 400)
        assert ei.value.code == "NOT_FOUND"
