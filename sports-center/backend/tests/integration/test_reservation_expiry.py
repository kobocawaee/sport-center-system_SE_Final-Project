"""Story 4.8：待繳費逾時自動取消 job（經 run_due_jobs）。"""
import pytest
from sqlalchemy import text

from app.modules.booking import jobs
from app.platform.scheduler import Job, JobRegistry, run_due_jobs
from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    at, book, client, env, mid, seed_reservation, vid,
)

pytestmark = pytest.mark.integration
DAY = "2026-11-06"


def _status(engine):
    with engine.connect() as c:
        q = "SELECT id, status, cancel_reason FROM reservation ORDER BY id"
        return [tuple(r) for r in c.execute(text(q)).all()]


def _tick(engine, now, reg=None):
    return run_due_jobs(now, engine, reg)


def _job(result):
    return next(j for j in result.jobs if j.name == "expire_pending_reservations")


def _pending(engine, hour=14, deadline_hour=10, email="m@x.com", venue="羽球場A"):
    seed_reservation(engine, email, venue, DAY, hour, status="pending_payment", deadline=at(DAY, deadline_hour))


def test_期限前不取消_期限當下與之後取消_且冪等(env):
    app, engine = env
    _pending(engine)
    assert _job(_tick(engine, at(DAY, 9, 59))).processed == 0
    assert _status(engine)[0][1] == "pending_payment"
    assert _job(_tick(engine, at(DAY, 10, 0))).processed == 1
    assert _status(engine) == [(_status(engine)[0][0], "cancelled", "payment_timeout")]
    again = _job(_tick(engine, at(DAY, 10, 1)))
    assert (again.processed, again.failed) == (0, 0)
    assert _status(engine)[0][1:] == ("cancelled", "payment_timeout")


def test_取消後他人可預約同時段(env):
    app, engine = env
    _pending(engine, hour=14, deadline_hour=10)
    _tick(engine, at(DAY, 10, 0))
    res = book(app, engine, who="o@x.com", day=DAY, hour=14)
    assert res.status_code == 201, res.text


def test_已確認與使用中不受影響(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 9, status="confirmed")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 11, status="in_use")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 13, status="completed")
    # now 取 11:30：使用中（11–12 點）尚未到結束時間，不會被 Story 4.9 的完成 job 改為已完成
    assert _job(_tick(engine, at(DAY, 11, 30))).processed == 0
    assert [s[1] for s in _status(engine)] == ["confirmed", "in_use", "completed"]


def test_逐筆交易_第二筆例外不影響其他(env):
    app, engine = env
    for h in (10, 12, 14):
        _pending(engine, hour=h, deadline_hour=8)
    ids = [s[0] for s in _status(engine)]

    def flaky(session, rid, now):
        if rid == ids[1]:
            raise RuntimeError("boom")
        jobs.handle(session, rid, now)

    reg = JobRegistry()
    reg.register(Job("expire_pending_reservations", jobs.find_due, flaky))
    r = _job(_tick(engine, at(DAY, 9), reg))
    assert (r.processed, r.failed) == (2, 1)
    assert [s[1] for s in _status(engine)] == ["cancelled", "pending_payment", "cancelled"]


def test_取消後不產生付款帳本(env):
    app, engine = env
    _pending(engine)
    _tick(engine, at(DAY, 10))
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM payment")).scalar_one() == 0


def test_惰性取消後續失敗_整個交易回滾_舊待繳費不被取消(env):
    """4.5 的刻意行為：新預約因別的原因失敗（如重疊）時，逾期舊預約維持原狀；之後仍由 job 取消。"""
    app, engine = env
    # 舊待繳費（逾期）與同時段已確認預約並存不可能（EXCLUDE），故改用另一個與新預約部分重疊的 confirmed
    seed_reservation(engine, "o@x.com", "羽球場A", "2026-11-05", 15, status="confirmed")
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-05", 14, status="pending_payment", deadline=at("2026-11-05", 9))
    res = book(app, engine, who="s@x.com", day="2026-11-05", hour=14, hours=2)  # 14–16 與 15 的 confirmed 重疊
    assert res.status_code == 409, res.text
    assert _status(engine)[1][1] == "pending_payment"
    assert _job(_tick(engine, at("2026-11-05", 10))).processed == 1
    assert _status(engine)[1][1:] == ("cancelled", "payment_timeout")


def test_不呼叫compliance(env):
    """R16：逾時取消不記點；job 模組不 import 任何 compliance 模組。

    目前尚無 compliance 模組與違規資料表（Epic 7），只能做此靜態檢查；
    Story 7.1 建立違規表後，須改為「取消後違規筆數為 0」（見 deferred-work.md）。"""
    import inspect

    imports = [l for l in inspect.getsource(jobs).splitlines() if l.startswith(("import ", "from "))]
    assert not any("compliance" in l for l in imports)
