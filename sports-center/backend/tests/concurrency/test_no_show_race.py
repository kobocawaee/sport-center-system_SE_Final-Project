"""Story 7.1：未到場判定 job 的並行正確性（scheduler.Job 規範要求）。

(a) 兩條連線同時處理同一筆到期預約：恰一筆違規、恰一則通知、預約為 no_show。
(b) 點交（now＝截止時間）與 mark_no_show（now＝截止＋1 秒）同時：不是「in_use＋0 違規」就是「no_show＋1 違規＋點交失敗」，不可兩者皆發生。
"""
import random
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.booking.no_show_job import NO_SHOW_JOB
from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from tests.integration.test_reservations import at, client, env, seed_reservation  # noqa: F401

pytestmark = pytest.mark.concurrency
ROUNDS = 8


def _rid(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT max(id) FROM reservation")).scalar_one()


def _counts(engine, rid):
    with engine.connect() as c:
        status = c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()
        vio = c.execute(text("SELECT count(*) FROM violation WHERE source_type='reservation' AND source_id=:i"), {"i": rid}).scalar_one()
        notes = c.execute(text("SELECT count(*) FROM notification WHERE event_type='violation_recorded'")).scalar_one()
    return status, vio, notes


def test_a_兩連線同時處理同一筆到期預約_恰一筆違規一則通知(env):
    app, engine = env
    register_notifier(NotificationService())
    for i in range(ROUNDS):
        day = f"2026-11-{10 + i:02d}"
        seed_reservation(engine, "m@x.com", "羽球場A", day, 19)
        rid = _rid(engine)
        barrier = Barrier(2)

        def work():
            barrier.wait()
            # run_due_jobs 有 advisory lock，第二個 tick 會整個略過，故各自開 Session 直接呼叫 handle
            with Session(engine) as session, session.begin():
                NO_SHOW_JOB.handle(session, rid, at(day, 19, 16))

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work), pool.submit(work)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        status, vio, notes = _counts(engine, rid)
        assert (status, vio) == ("no_show", 1), (i, status, vio)
        assert notes == i + 1, "每一輪恰一則通知（累計）"


def test_b_點交與未到場判定同時_不會兩者都發生(env):
    app, engine = env
    register_notifier(NotificationService())
    outcomes = set()
    for i in range(ROUNDS):
        day = f"2026-11-{10 + i:02d}"
        seed_reservation(engine, "m@x.com", "羽球場A", day, 19)
        rid = _rid(engine)
        app.state.clock = FixedClock(at(day, 19, 15))  # 點交的 now＝截止時間，仍在窗內
        c = client(app, "front_desk")
        barrier = Barrier(2)

        def check_in():
            barrier.wait()
            return c.post(f"/api/v1/reservations/{rid}/check-in")

        def judge():
            barrier.wait()
            time.sleep(random.uniform(0, 0.04))  # 隨機錯開，讓兩種先後順序都有機會出現
            with Session(engine) as session, session.begin():
                NO_SHOW_JOB.handle(session, rid, at(day, 19, 15).replace(second=1))  # 截止後一秒

        with ThreadPoolExecutor(2) as pool:
            fc, fj = pool.submit(check_in), pool.submit(judge)
            res = fc.result()
            fj.result()
        status, vio, _ = _counts(engine, rid)
        if status == "in_use":
            assert vio == 0 and res.status_code == 200, (status, vio, res.text)
        else:
            assert status == "no_show" and vio == 1, (status, vio)
            assert res.status_code == 422 and res.json()["error"]["code"] == "RESERVATION_NOT_CONFIRMED", res.text
        outcomes.add(status)
    print(f"\n[no_show race] {ROUNDS} 輪結果：{sorted(outcomes)}")
