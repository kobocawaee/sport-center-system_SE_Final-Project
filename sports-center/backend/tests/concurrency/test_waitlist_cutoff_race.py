"""Story 8.4：候補截止 job 的並行正確性（scheduler.Job 規範）。

(a) 兩條連線同時處理同一筆到期候補：恰一則通知、報名為 cancelled。
(b) 鎖有效：另一條連線先占住 member 列，handle 被擋住，放開後才完成（鎖被拿掉時是逾時失敗而不是卡住）。
(c) 報名列被占住時以 SKIP LOCKED 立刻略過，不通知。
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Thread

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.courses.jobs import WAITLIST_CUTOFF_JOB
from app.modules.identity.notification_service import NotificationService
from app.platform.notify import register_notifier
from tests.integration.test_courses import client, env  # noqa: F401
from tests.integration.test_enrollment import add_member, rows, seed_enrollment, setup
from tests.integration.test_waitlist import START_AT

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R5")]
ROUNDS = 8
NOW = START_AT.replace(hour=8)  # 開始前 2 小時，剛好截止


def _notes(engine):
    return rows(engine, "SELECT 1 FROM notification WHERE event_type='waitlist_cancelled'")


def test_a_兩連線同時處理同一筆到期候補_恰一則通知(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    for i in range(ROUNDS):
        eid = seed_enrollment(engine, add_member(engine, f"w{i}@x.com"), sid, "waitlisted", None)
        barrier = Barrier(2)

        def work():
            barrier.wait()
            with Session(engine) as session, session.begin():
                WAITLIST_CUTOFF_JOB.handle(session, eid, NOW)

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work), pool.submit(work)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        assert rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=eid)[0]["status"] == "cancelled"
        assert len(_notes(engine)) == i + 1


def _handle_thread(engine, eid):
    box = {}

    def go():
        try:
            with Session(engine) as session, session.begin():
                session.execute(text("SET LOCAL lock_timeout = '20s'"))  # 保險：鎖沒放開也不會永遠卡住
                WAITLIST_CUTOFF_JOB.handle(session, eid, NOW)
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = Thread(target=go, daemon=True)
    t.start()
    return t, box


def test_b_member列被占住_handle等待_放開後完成(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    mem = add_member(engine, "w@x.com")
    eid = seed_enrollment(engine, mem, sid, "waitlisted", None)
    conn = engine.connect()
    try:
        conn.execute(text("SELECT id FROM member WHERE id=:i FOR UPDATE"), {"i": mem})
        t, box = _handle_thread(engine, eid)
        t.join(1.0)
        assert t.is_alive(), "member 列被占住時 handle 應等待"
        assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "waitlisted"
    finally:
        conn.rollback()
        conn.close()
    t.join(20)
    assert not t.is_alive() and "error" not in box
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "cancelled" and len(_notes(engine)) == 1


def test_c_報名列被占住_handle以SKIP_LOCKED略過_無通知(env):
    app, engine, *_, sid, _ = setup(env)
    register_notifier(NotificationService())
    eid = seed_enrollment(engine, add_member(engine, "w@x.com"), sid, "waitlisted", None)
    conn = engine.connect()
    try:
        conn.execute(text("SELECT id FROM enrollment WHERE id=:i FOR UPDATE"), {"i": eid})
        t, box = _handle_thread(engine, eid)
        t.join(10)
        assert not t.is_alive() and "error" not in box
        assert len(_notes(engine)) == 0
    finally:
        conn.rollback()
        conn.close()
    assert rows(engine, "SELECT status FROM enrollment")[0]["status"] == "waitlisted"
