"""Story 7.1：未到場判定 job `mark_no_show` 與 `compliance.record_violation`。"""
import pytest
from sqlalchemy import text

from app.modules.booking import no_show_job
from app.modules.compliance import public as compliance
from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from app.platform.scheduler import Job, JobRegistry, run_due_jobs
from app.platform.uow import UnitOfWork
from sqlalchemy.orm import Session
from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    at, book, client, env, mid, seed_reservation,
)

pytestmark = pytest.mark.integration
DAY = "2026-11-06"


def _tick(engine, now):
    return run_due_jobs(now, engine)


def _job(result):
    return next(j for j in result.jobs if j.name == "mark_no_show")


def _status(engine):
    with engine.connect() as c:
        return [r[0] for r in c.execute(text("SELECT status FROM reservation ORDER BY id")).all()]


def violations(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM violation ORDER BY id")).mappings().all()]


def notes(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT member_id, event_type, content FROM notification ORDER BY id")).mappings().all()]


def _confirmed(engine, hour=19, email="m@x.com", status="confirmed"):
    seed_reservation(engine, email, "羽球場A", DAY, hour, status=status)


@pytest.mark.rule("R7")
def test_AC1_截止當秒仍可點交_下一秒判定未到場(env):
    app, engine = env
    register_notifier(NotificationService())
    _confirmed(engine)
    r = _job(_tick(engine, at(DAY, 19, 15)))  # 截止那一秒（19:15:00）
    assert (r.processed, r.failed) == (0, 0)
    assert _status(engine) == ["confirmed"] and violations(engine) == [] and notes(engine) == []
    # 同一秒仍可點交（與 check_in 同一套判斷）
    app.state.clock = FixedClock(at(DAY, 19, 15))
    with engine.connect() as c:
        rid = c.execute(text("SELECT id FROM reservation")).scalar_one()
    res = client(app, "front_desk").post(f"/api/v1/reservations/{rid}/check-in")
    assert res.status_code == 200, res.text
    with engine.begin() as c:
        c.execute(text("UPDATE reservation SET status='confirmed'"))  # 還原，繼續測下一秒
    r = _job(run_due_jobs(at(DAY, 19, 15).replace(second=1), engine))
    assert (r.processed, r.failed) == (1, 0)
    assert _status(engine) == ["no_show"]
    (v,) = violations(engine)
    assert (v["member_id"], v["source_type"], v["reason"], v["revoked"]) == (mid(engine, "m@x.com"), "reservation", "no_show", False)
    (n,) = notes(engine)
    assert n["event_type"] == "violation_recorded" and n["member_id"] == v["member_id"]
    assert "未到場（羽球場A，2026/11/06 19:00）" in n["content"] and "累計 1 點" in n["content"]


def test_D3_規則參數改變截止時間_不寫死(env):
    app, engine = env
    _confirmed(engine)
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='30' WHERE param_key='checkin_window_minutes'"))
    try:
        assert _job(_tick(engine, at(DAY, 19, 20))).processed == 0  # 15 分鐘時已過，30 分鐘時仍在窗內
        assert _job(run_due_jobs(at(DAY, 19, 30).replace(second=1), engine)).processed == 1
    finally:
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='15' WHERE param_key='checkin_window_minutes'"))


def test_AC2_未到場後時段可被他人預約(env):
    app, engine = env
    _confirmed(engine, hour=19)
    _tick(engine, at(DAY, 19, 16))
    assert _status(engine) == ["no_show"]
    res = book(app, engine, who="o@x.com", day=DAY, hour=19)
    assert res.status_code == 201, res.text


def test_AC3_連跑兩次_第二次無副作用(env):
    app, engine = env
    register_notifier(NotificationService())
    _confirmed(engine)
    assert _job(_tick(engine, at(DAY, 19, 16))).processed == 1
    again = _job(_tick(engine, at(DAY, 19, 17)))
    assert (again.processed, again.failed) == (0, 0)
    assert len(violations(engine)) == 1 and len(notes(engine)) == 1 and _status(engine) == ["no_show"]


def _uow(engine, now):
    session = Session(engine)
    return session, UnitOfWork(session, now)


@pytest.mark.rule("R7")
def test_AC4_同來源未撤銷違規_不重複記點也不重複通知(env):
    app, engine = env
    register_notifier(NotificationService())
    m = mid(engine, "m@x.com")
    now = at(DAY, 20)
    args = (m, "reservation", 77, "no_show", now)
    kw = {"source_name": "羽球場A", "occurred_at": at(DAY, 19)}
    session, uow = _uow(engine, now)
    with session.begin():
        assert compliance.record_violation(uow, *args, **kw) is not None
    session, uow = _uow(engine, now)
    with session.begin():
        assert compliance.record_violation(uow, *args, **kw) is None
    assert len(violations(engine)) == 1 and len(notes(engine)) == 1


def test_AC4_撤銷後同來源可再記點(env):
    """partial unique 只涵蓋未撤銷；撤銷流程屬 7.3，這裡直接改資料驗證約束形狀。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    with engine.begin() as c:
        sid = c.execute(text("SELECT id FROM staff LIMIT 1")).scalar_one()
        c.execute(text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',5,'no_show',now())"), {"m": m})
        c.execute(text("UPDATE violation SET revoked=true, revoke_reason='申訴成立', revoked_by=:s, revoked_at=now()"), {"s": sid})
    session, uow = _uow(engine, at(DAY, 20))
    with session.begin():
        assert compliance.record_violation(uow, m, "reservation", 5, "no_show", at(DAY, 20), "羽球場A", at(DAY, 19)) is not None
    assert len(violations(engine)) == 2


def test_AC5_逾時取消不記違規_資料庫斷言(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 14, status="pending_payment", deadline=at(DAY, 10))
    _tick(engine, at(DAY, 10, 1))
    assert _status(engine) == ["cancelled"]
    # 就算之後遠過了點交時間，也不會被當成未到場
    _tick(engine, at(DAY, 23))
    assert _status(engine) == ["cancelled"] and violations(engine) == []


def test_AC6_通知失敗_整筆回滾_預約維持confirmed(env):
    app, engine = env
    real = NotificationService()

    class Boom:
        wrote = 0

        def notify(self, uow, member_id, event_type, payload):
            real.notify(uow, member_id, event_type, payload)  # 先真的寫入同一交易，之後拋錯，證明通知列也一併回滾
            Boom.wrote += 1
            raise RuntimeError("notify down")

    register_notifier(Boom())
    _confirmed(engine)
    r = _job(_tick(engine, at(DAY, 19, 16)))
    assert (r.processed, r.failed) == (0, 1) and Boom.wrote == 1
    assert _status(engine) == ["confirmed"] and violations(engine) == [] and notes(engine) == []


@pytest.mark.parametrize("status", ["in_use", "cancelled", "completed", "pending_payment", "no_show"])
def test_AC7_不是confirmed一律不處理(env, status):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19, status=status, deadline=at(DAY, 18) if status == "pending_payment" else None)
    # 逾期的 pending_payment 由 expire job 取消，與本 job 無關；只跑 mark_no_show
    reg = JobRegistry()
    reg.register(Job("mark_no_show", no_show_job.find_due, no_show_job.handle))
    r = run_due_jobs(at(DAY, 23), engine, reg).jobs[0]
    assert (r.processed, r.failed) == (0, 0)
    assert _status(engine) == [status] and violations(engine) == []


def test_已付款後取消的預約不處理(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19, status="cancelled", reason="member_cancelled")
    assert _job(_tick(engine, at(DAY, 23))).processed == 0
    assert violations(engine) == []


def test_多筆逐筆交易_第二筆例外不影響其他(env):
    app, engine = env
    for h in (9, 11, 13):
        _confirmed(engine, hour=h)
    with engine.connect() as c:
        ids = [r[0] for r in c.execute(text("SELECT id FROM reservation ORDER BY id")).all()]

    def flaky(session, rid, now):
        if rid == ids[1]:
            raise RuntimeError("boom")
        no_show_job.handle(session, rid, now)

    reg = JobRegistry()
    reg.register(Job("mark_no_show", no_show_job.find_due, flaky))
    r = run_due_jobs(at(DAY, 23), engine, reg).jobs[0]
    assert (r.processed, r.failed) == (2, 1)
    assert _status(engine) == ["no_show", "confirmed", "no_show"] and len(violations(engine)) == 2


@pytest.mark.rule("R7")
def test_記點達門檻會停權_且停權中再記點不新增停權列(env):
    """7.1 的停權判定占位已由 7.2 實作（細節見 test_suspension.py）；這裡只確認 job 路徑同樣會走到。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    for i in range(4):
        session, uow = _uow(engine, at(DAY, 20).replace(minute=i))
        with session.begin():
            compliance.record_violation(uow, m, "reservation", 100 + i, "no_show", uow.now, "羽球場A", at(DAY, 19))
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM suspension")).scalar_one() == 1
    assert len(violations(engine)) == 4


def test_job已註冊於registry():
    from app.main import create_app  # noqa: F401  匯入 app.main 時已註冊
    from app.platform.scheduler import registry

    assert [j.name for j in registry.jobs()].count("mark_no_show") == 1


@pytest.mark.rule("R7")
def test_累計點數_第二點與撤銷後不計(env):
    """`total_points` 為該會員未撤銷筆數（含本次）：第 2 點顯示 2；撤銷一筆後再記，是 2 而不是 3。"""
    app, engine = env
    register_notifier(NotificationService())
    m = mid(engine, "m@x.com")

    def record(sid):
        session, uow = _uow(engine, at(DAY, 20))
        with session.begin():
            assert compliance.record_violation(uow, m, "reservation", sid, "no_show", at(DAY, 20), "羽球場A", at(DAY, 19)) is not None

    record(1)
    record(2)
    assert "累計 2 點" in notes(engine)[-1]["content"]
    with engine.begin() as c:
        sid = c.execute(text("SELECT id FROM staff LIMIT 1")).scalar_one()
        c.execute(text("UPDATE violation SET revoked=true, revoke_reason='申訴成立', revoked_by=:s, revoked_at=now() WHERE source_id=1"), {"s": sid})
    record(3)
    assert "累計 2 點" in notes(engine)[-1]["content"]  # 已撤銷的不計


def test_違規插入遇到非重複的完整性錯誤_重新拋出而不是吞掉(env):
    """savepoint 只攔 `uq_violation_source_active`；不存在的會員（外鍵）必須拋 IntegrityError。"""
    from sqlalchemy.exc import IntegrityError

    app, engine = env
    register_notifier(NotificationService())
    session, uow = _uow(engine, at(DAY, 20))
    with pytest.raises(IntegrityError):
        with session.begin():
            compliance.record_violation(uow, 999999, "reservation", 1, "no_show", at(DAY, 20), "羽球場A", at(DAY, 19))
    assert violations(engine) == []
