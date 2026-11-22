"""Story 8.8：課程點名的並行基本正確性（鎖順序 member → course_session → enrollment）。

(a) 兩位教練請求同時把同一筆報名標缺席：恰一筆違規、恰一則通知，不死結。
(b) 兩個請求以相反順序標同一批報名（兩位會員）：不死結，每位會員恰一筆違規。
進階並行（與取消、停權交錯等）留給 Story 8.10。
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.modules.courses import service as courses_service
from app.modules.identity.notification_service import NotificationService
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from tests.integration.test_courses import env  # noqa: F401  env 為 fixture
from tests.integration.test_enrollment import add_member, rows, seed_enrollment, setup

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R7")]
ROUNDS = 6
START = "'2026-11-08 10:00+08'::timestamptz"
NOW = datetime(2026, 11, 8, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


def _race(engine, coach, sid, marks_a, marks_b):
    barrier = Barrier(2)

    def work(marks):
        barrier.wait()
        courses_service.roll_call(engine, FixedClock(NOW), Principal("staff", coach, "coach"), sid, marks)

    with ThreadPoolExecutor(2) as pool:
        for f in [pool.submit(work, marks_a), pool.submit(work, marks_b)]:
            f.result()  # 任一條拋錯（含死結）都會在此失敗


def _reset(engine):
    with engine.begin() as c:
        c.execute(text("DELETE FROM notification"))
        c.execute(text("DELETE FROM suspension"))
        c.execute(text("DELETE FROM violation"))
        c.execute(text("UPDATE enrollment SET status='enrolled'"))


def test_a_同一筆報名並行標缺席_恰一筆違規一則通知(env):
    register_notifier(NotificationService())
    app, engine, ids, _, sid, _ = setup(env, start=START)
    e = seed_enrollment(engine, add_member(engine, "a@x.com"), sid, "enrolled")
    for i in range(ROUNDS):
        _reset(engine)
        m = [{"enrollment_id": e, "result": "absent"}]
        _race(engine, ids["c01"], sid, m, m)
        assert rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=e)[0]["status"] == "absent", i
        assert rows(engine, "SELECT count(*) AS n FROM violation")[0]["n"] == 1, i
        assert rows(engine, "SELECT count(*) AS n FROM notification WHERE event_type='violation_recorded'")[0]["n"] == 1, i


def test_b_相反順序標同一批報名_不死結_每位會員恰一筆違規(env):
    register_notifier(NotificationService())
    app, engine, ids, _, sid, _ = setup(env, start=START)
    e1 = seed_enrollment(engine, add_member(engine, "a@x.com"), sid, "enrolled")
    e2 = seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "enrolled")
    fwd = [{"enrollment_id": e1, "result": "absent"}, {"enrollment_id": e2, "result": "absent"}]
    for i in range(ROUNDS):
        _reset(engine)
        _race(engine, ids["c01"], sid, fwd, list(reversed(fwd)))
        assert rows(engine, "SELECT count(*) AS n FROM violation")[0]["n"] == 2, i
        assert {r["status"] for r in rows(engine, "SELECT status FROM enrollment")} == {"absent"}, i
