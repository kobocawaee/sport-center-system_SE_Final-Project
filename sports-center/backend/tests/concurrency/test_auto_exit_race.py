"""Story 5.8：兩條連線同時處理同一筆到期 entry，只被處理一次、只扣一次（scheduler.Job 規範要求）。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy.orm import Session

from app.modules.access.jobs import AUTO_EXIT_JOB
from tests.integration.test_auto_exit import add_entry, at, entry_of, uses_of
from tests.integration.test_entry_scan import base
from tests.integration.test_ticket_types import env  # noqa: F401  (env 為 fixture)

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R15")]
ROUNDS = 8


def test_兩連線同時處理同一筆_只處理一次只扣一次(env):
    app, engine, ids, no, fd = base(env)
    for i in range(ROUNDS):
        eid = add_entry(engine, ids, "健身房", 10 + i, at(5, 19), left=5)  # 19:00 入場、22:00 閉館，計費 3 小時：5 → 3
        barrier = Barrier(2)

        def work():
            barrier.wait()
            # 各自的 Session 與交易；run_due_jobs 有 advisory lock，第二個 tick 會整個略過，故直接呼叫 handle
            with Session(engine) as session, session.begin():
                AUTO_EXIT_JOB.handle(session, eid, at(5, 22))

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work), pool.submit(work)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        assert entry_of(engine, eid)["exit_at"] == at(5, 22)
        assert uses_of(engine, eid) == 3, "只能扣一次（不得被兩條連線各扣一次）"
