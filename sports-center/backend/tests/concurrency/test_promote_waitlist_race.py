"""Story 8.6：逾期 job、補掃 job 與遞補的並行正確性（scheduler.Job 規範）。

(a) 兩連線同時處理同一筆逾期待繳費：恰一則 promotion_expired、下一位恰被遞補一次。
(b) member 列被占住時逾期 handle 等待，放開後才完成（鎖前置有效）。
(c) 逾期當下付款 vs job：結果只有「已付款且 enrolled」或「已取消且無 payment」。
(d) 兩連線同時補掃同一場次：只遞補空位數，不重複遞補。
(e) 取消報名（遞補）與補掃同時進行：無死結、不超額。
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Thread

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.courses.jobs import EXPIRE_PENDING_JOB, PROMOTE_SWEEP_JOB
from app.modules.identity.notification_service import NotificationService
from app.modules.payments import service as payments
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.notify import register_notifier
from tests.integration.test_courses import client, env  # noqa: F401
from tests.integration.test_enrollment import NOW, add_member, rows, setup
from tests.integration.test_promote_waitlist import fill, notes, seed, st, waiters

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R5")]
ROUNDS = 6


def _pending(engine, sid, email, deadline):
    mem = add_member(engine, email)
    return mem, seed(engine, mem, sid, "pending_payment", 0, 400, deadline)


def test_a_兩連線同時處理同一筆逾期_恰一則通知_下一位恰遞補一次(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    deadline = NOW + timedelta(hours=1)
    for i in range(ROUNDS):
        with engine.begin() as c:
            c.execute(text("DELETE FROM notification"))
            c.execute(text("DELETE FROM enrollment"))
        fill(engine, sid, 1, f"f{i}-")
        _, pend = _pending(engine, sid, f"p{i}@x.com", deadline)
        (_, eb), (_, ec) = waiters(engine, sid, [f"b{i}", f"c{i}"])
        barrier = Barrier(2)

        def work():
            barrier.wait()
            with Session(engine) as session, session.begin():
                EXPIRE_PENDING_JOB.handle(session, pend, deadline)

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work), pool.submit(work)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        assert st(engine, pend) == "cancelled"
        assert (st(engine, eb), st(engine, ec)) == ("pending_payment", "waitlisted")
        assert len(notes(engine, "promotion_expired")) == 1 and len(notes(engine, "waitlist_promoted")) == 1


def _thread(fn):
    box = {}

    def go():
        try:
            fn()
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = Thread(target=go, daemon=True)
    t.start()
    return t, box


def test_b_member列被占住_逾期handle等待_放開後完成(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    deadline = NOW + timedelta(hours=1)
    mem, pend = _pending(engine, sid, "p@x.com", deadline)

    def run():
        with Session(engine) as session, session.begin():
            session.execute(text("SET LOCAL lock_timeout = '20s'"))
            EXPIRE_PENDING_JOB.handle(session, pend, deadline)

    conn = engine.connect()
    try:
        conn.execute(text("SELECT id FROM member WHERE id=:i FOR UPDATE"), {"i": mem})
        t, box = _thread(run)
        t.join(1.0)
        assert t.is_alive(), "member 列被占住時 handle 應等待"
        assert st(engine, pend) == "pending_payment"
    finally:
        conn.rollback()
        conn.close()
    t.join(20)
    assert not t.is_alive() and "error" not in box
    assert st(engine, pend) == "cancelled" and len(notes(engine, "promotion_expired")) == 1


def test_b2_候補會員列被占住_逾期handle也等待_鎖前置在場次鎖之前(env):
    """遞補要鎖候補者會員；先鎖會員才鎖場次：占住候補者的 member 列時，handle 在鎖場次前就被擋，場次列保持可被他人鎖。"""
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    deadline = NOW + timedelta(hours=1)
    fill(engine, sid, 1)
    _, pend = _pending(engine, sid, "p@x.com", deadline)
    ((b, eb),) = waiters(engine, sid, ["b"])

    def run():
        with Session(engine) as session, session.begin():
            session.execute(text("SET LOCAL lock_timeout = '20s'"))
            EXPIRE_PENDING_JOB.handle(session, pend, deadline)

    conn = engine.connect()
    try:
        conn.execute(text("SELECT id FROM member WHERE id=:i FOR UPDATE"), {"i": b})
        t, box = _thread(run)
        t.join(1.0)
        assert t.is_alive(), "候補者 member 列被占住時 handle 應等待"
        with engine.connect() as other:  # 場次列此時不應被 handle 持有
            other.execute(text("SET lock_timeout = '1s'"))
            other.execute(text("SELECT id FROM course_session WHERE id=:i FOR UPDATE"), {"i": sid})
            other.rollback()
    finally:
        conn.rollback()
        conn.close()
    t.join(20)
    assert not t.is_alive() and "error" not in box
    assert (st(engine, pend), st(engine, eb)) == ("cancelled", "pending_payment")


def test_c_逾期當下付款與job並行_只有已付款或已取消二擇一(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    deadline = NOW + timedelta(hours=1)
    for i in range(ROUNDS):
        mem, pend = _pending(engine, sid, f"p{i}@x.com", deadline)
        barrier = Barrier(2)
        outcome = {}

        def pay():
            barrier.wait()
            try:
                payments.pay_online(
                    engine, FixedClock(deadline - timedelta(seconds=1)), Principal("member", mem),
                    "enrollment", {"enrollment_id": pend}, "success", f"k{i}",
                )
                outcome["pay"] = "ok"
            except DomainError as e:
                outcome["pay"] = e.code

        def expire():
            barrier.wait()
            with Session(engine) as session, session.begin():
                EXPIRE_PENDING_JOB.handle(session, pend, deadline)

        with ThreadPoolExecutor(2) as pool:
            fp, fe = pool.submit(pay), pool.submit(expire)
            fp.result(), fe.result()
        status = st(engine, pend)
        n_pay = len(rows(engine, "SELECT 1 FROM payment WHERE source_type='enrollment' AND source_id=:i", i=pend))
        assert (status, n_pay) in (("enrolled", 1), ("cancelled", 0)), (status, n_pay, outcome)
        assert (status == "enrolled") == (outcome["pay"] == "ok")
        with engine.begin() as c:
            c.execute(text("DELETE FROM payment"))
            c.execute(text("DELETE FROM enrollment"))


def test_d_兩連線同時補掃同一場次_只遞補空位數(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    for i in range(ROUNDS):
        with engine.begin() as c:
            c.execute(text("DELETE FROM notification"))
            c.execute(text("DELETE FROM enrollment"))
        fill(engine, sid, 1, f"f{i}-")  # 名額 2：1 個空位
        (_, ea), (_, eb), (_, ec) = waiters(engine, sid, [f"a{i}", f"b{i}", f"c{i}"])
        barrier = Barrier(2)

        def work():
            barrier.wait()
            with Session(engine) as session, session.begin():
                PROMOTE_SWEEP_JOB.handle(session, sid, NOW)

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work), pool.submit(work)]:
                f.result()
        assert [st(engine, e) for e in (ea, eb, ec)] == ["pending_payment", "waitlisted", "waitlisted"]
        assert len(notes(engine, "waitlist_promoted")) == 1


def test_e_取消報名遞補與補掃並行_無死結_不超額(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    for i in range(ROUNDS):
        with engine.begin() as c:
            c.execute(text("DELETE FROM notification"))
            c.execute(text("DELETE FROM enrollment"))
        xs = fill(engine, sid, 2, f"f{i}-")
        (_, ea), (_, eb) = waiters(engine, sid, [f"a{i}", f"b{i}"])
        app.state.clock = FixedClock(NOW)
        mem = rows(engine, "SELECT member_id FROM enrollment WHERE id=:i", i=xs[0])[0]["member_id"]
        barrier = Barrier(2)

        def cancel():
            barrier.wait()
            from app.modules.courses.service import cancel_enrollment

            cancel_enrollment(engine, app.state.clock, Principal("member", mem), xs[0])

        def sweep():
            barrier.wait()
            with Session(engine) as session, session.begin():
                PROMOTE_SWEEP_JOB.handle(session, sid, NOW)

        with ThreadPoolExecutor(2) as pool:
            fc, fs = pool.submit(cancel), pool.submit(sweep)
            fc.result(), fs.result()
        occupied = rows(
            engine,
            "SELECT count(*) AS n FROM enrollment WHERE session_id=:s AND status IN ('enrolled','pending_payment')",
            s=sid,
        )[0]["n"]
        assert occupied == 2 and st(engine, ea) == "pending_payment" and st(engine, eb) == "waitlisted"
