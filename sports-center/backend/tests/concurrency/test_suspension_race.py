"""Story 7.2 AC8：兩個請求同時使同一會員達門檻，只產生一筆停權。

(a) 並行：兩條連線各自 `record_violation`（不同來源），結果必為 1 筆停權、2 筆新違規。
(b) 鎖有效：另一條連線用 `FOR NO KEY UPDATE` 占住會員列（只擋 `FOR UPDATE`，不擋違規插入的外鍵檢查，
    所以拿掉 `lock_member` 時流程不會被擋住，測試就會失敗），確認 `record_violation` 被擋住，放開後才完成。
    擋住的判斷有逾時，鎖失效時測試是失敗而不是卡住；佔鎖的連線一律 rollback。
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.compliance import public as compliance
from app.modules.identity.notification_service import NotificationService
from app.platform.notify import register_notifier
from app.platform.uow import UnitOfWork
from tests.concurrency.test_no_show_race import _holding, _spawn
from tests.integration.test_reservations import NOW, env, mid  # noqa: F401  env 為 fixture
from datetime import timedelta

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R7")]
ROUNDS = 8


def _seed_two_points(engine, m):
    """已有 2 點（時間早於後面的 now），再 1 點就達門檻。"""
    with engine.begin() as c:
        c.execute(text("DELETE FROM notification"))
        c.execute(text("DELETE FROM suspension"))
        c.execute(text("DELETE FROM violation"))
        for i in range(2):
            c.execute(
                text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',:s,'no_show',:at)"),
                {"m": m, "s": 900 + i, "at": NOW - timedelta(hours=2 - i)},
            )


def _counts(engine):
    with engine.connect() as c:
        s = c.execute(text("SELECT count(*) FROM suspension")).scalar_one()
        v = c.execute(text("SELECT count(*) FROM violation")).scalar_one()
        n = c.execute(text("SELECT count(*) FROM notification WHERE event_type='suspension_started'")).scalar_one()
    return s, v, n


def _record(engine, m, sid, lock_timeout="20s"):
    with Session(engine) as session, session.begin():
        session.execute(text(f"SET LOCAL lock_timeout = '{lock_timeout}'"))  # 保險：鎖沒放開也不會永遠卡住
        compliance.record_violation(UnitOfWork(session, NOW), m, "reservation", sid, "no_show", NOW, "羽球場A", NOW)


def test_a_兩請求同時使會員達門檻_只產生一筆停權(env):
    app, engine = env
    register_notifier(NotificationService())
    m = mid(engine, "m@x.com")
    for i in range(ROUNDS):
        _seed_two_points(engine, m)
        barrier = Barrier(2)

        def work(sid):
            barrier.wait()
            _record(engine, m, sid)

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(work, 1000), pool.submit(work, 1001)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        assert _counts(engine) == (1, 4, 1), (i, _counts(engine))


def test_b_會員列被占住_建立停權的流程必須等待_放開後完成(env):
    app, engine = env
    register_notifier(NotificationService())
    m = mid(engine, "m@x.com")
    _seed_two_points(engine, m)
    with _holding(engine, ("SELECT 1 FROM member WHERE id = :m FOR NO KEY UPDATE", {"m": m})):
        t, box = _spawn(lambda: _record(engine, m, 1000))
        t.join(2)
        blocked = t.is_alive()
        assert _counts(engine) == (0, 2, 0), "被擋住時不得已寫入違規或停權"
    t.join(15)
    assert blocked, "會員列被占住時，record_violation 應被擋住（lock_member）"
    assert not t.is_alive() and "error" not in box, box.get("error")
    assert _counts(engine) == (1, 3, 1)
