"""Story 7.1：未到場判定 job 的並行正確性（scheduler.Job 規範要求）。

(a) 兩條連線同時處理同一筆到期預約：恰一筆違規、恰一則通知、預約為 no_show。
(b) 點交（now＝截止時間）與 mark_no_show（now＝截止＋1 秒）：先後順序用「先占住交易」確定，兩種順序各一個測試；
    結果必為「in_use＋0 違規」或「no_show＋1 違規＋點交失敗」，不可兩者皆發生。
(c) 鎖有效：條件式 UPDATE 本身已讓結果不變式成立，只看結果偵測不到鎖被拿掉，所以另一條連線先占住 member／venue／reservation 列，
    確認 handle 被擋住（或 reservation 被占住時以 SKIP LOCKED 立刻略過），放開後才完成。擋住的判斷有逾時，鎖失效時測試是失敗而不是卡住。
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier, Thread

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.booking.no_show_job import NO_SHOW_JOB
from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from tests.integration.test_reservations import at, client, env, seed_reservation  # noqa: F401

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R7")]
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


def _ids(engine, rid):
    with engine.connect() as c:
        return tuple(c.execute(text("SELECT member_id, venue_id FROM reservation WHERE id=:i"), {"i": rid}).one())


def _spawn(fn):
    """在背景執行緒跑 fn；例外收進 box，不讓執行緒默默消失。"""
    box = {}

    def run():
        try:
            box["result"] = fn()
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = Thread(target=run, daemon=True)
    t.start()
    return t, box


def _handle_thread(engine, rid, now):
    def go():
        with Session(engine) as session, session.begin():
            session.execute(text("SET LOCAL lock_timeout = '20s'"))  # 保險：鎖沒放開也不會永遠卡住
            NO_SHOW_JOB.handle(session, rid, now)

    return _spawn(go)


@contextmanager
def _holding(engine, *stmts):
    """另一條連線開交易占住鎖；離開時一定 rollback（含測試寫錯、斷言失敗）。"""
    conn = engine.connect()
    try:
        for sql, params in stmts:
            conn.execute(text(sql), params)
        yield conn
    finally:
        conn.rollback()
        conn.close()


def _seed(engine, day="2026-11-10"):
    seed_reservation(engine, "m@x.com", "羽球場A", day, 19)
    rid = _rid(engine)
    return day, rid, *_ids(engine, rid)


# ---- (b) 點交 vs 判定未到場：順序確定 ----

def test_b1_判定先占住交易_點交必須等待_放開後點交失敗(env):
    app, engine = env
    register_notifier(NotificationService())
    day, rid, _m, _v = _seed(engine)
    app.state.clock = FixedClock(at(day, 19, 15))  # 點交的 now＝截止時間，仍在窗內
    c = client(app, "front_desk")
    judge = Session(engine)
    try:
        judge.begin()
        NO_SHOW_JOB.handle(judge, rid, at(day, 19, 15).replace(second=1))  # 截止後一秒；已持鎖、尚未 commit
        t, box = _spawn(lambda: c.post(f"/api/v1/reservations/{rid}/check-in"))
        t.join(2)
        blocked = t.is_alive()
    finally:
        judge.commit() if judge.in_transaction() else None  # 放開鎖，點交才會繼續
        judge.close()
    t.join(15)
    assert blocked, "判定持鎖時，點交應被擋住"
    assert not t.is_alive() and "error" not in box, box.get("error")
    res = box["result"]
    assert res.status_code == 422 and res.json()["error"]["code"] == "RESERVATION_NOT_CONFIRMED", res.text
    status, vio, _ = _counts(engine, rid)
    assert (status, vio) == ("no_show", 1)


def test_b2_點交先占住交易_判定必須等待_放開後不處理(env):
    app, engine = env
    register_notifier(NotificationService())
    day, rid, m, v = _seed(engine)
    with _holding(
        engine,
        ("SELECT 1 FROM member WHERE id=:m FOR UPDATE", {"m": m}),
        ("SELECT 1 FROM venue WHERE id=:v FOR UPDATE", {"v": v}),
        ("UPDATE reservation SET status='in_use' WHERE id=:r", {"r": rid}),  # 等同點交已完成、尚未 commit
    ) as conn:
        t, box = _handle_thread(engine, rid, at(day, 19, 15).replace(second=1))
        t.join(2)
        blocked = t.is_alive()
        conn.commit()  # 點交 commit 後放開
    t.join(15)
    assert blocked, "點交持鎖時，判定應被擋住"
    assert not t.is_alive() and "error" not in box, box.get("error")
    status, vio, notes = _counts(engine, rid)
    assert (status, vio, notes) == ("in_use", 0, 0)


# ---- (c) 鎖有效 ----

@pytest.mark.parametrize(
    "sql",
    [
        # FOR NO KEY UPDATE 與 lock_member 的 FOR UPDATE 衝突，但不擋違規、通知寫入時的外鍵檢查（KEY SHARE）；
        # 否則 lock_member 被拿掉時，handle 仍會在外鍵處被擋住，測試就偵測不到
        "SELECT 1 FROM member WHERE id=:m FOR NO KEY UPDATE",
        "SELECT 1 FROM venue WHERE id=:v FOR UPDATE",
    ],
    ids=["member鎖", "venue鎖"],
)
def test_c_占住_member_或_venue_列時_handle被擋住_放開後完成(env, sql):
    app, engine = env
    register_notifier(NotificationService())
    day, rid, m, v = _seed(engine)
    with _holding(engine, (sql, {"m": m, "v": v})):
        t, box = _handle_thread(engine, rid, at(day, 19, 16))
        t.join(2)
        blocked = t.is_alive()
    t.join(15)
    assert blocked, "鎖被占住時 handle 應等待（鎖被拿掉時不會等）"
    assert not t.is_alive() and "error" not in box, box.get("error")
    status, vio, _ = _counts(engine, rid)
    assert (status, vio) == ("no_show", 1)


def test_c_reservation列被占住_handle以SKIP_LOCKED立刻略過(env):
    app, engine = env
    register_notifier(NotificationService())
    day, rid, _m, _v = _seed(engine)
    with _holding(engine, ("SELECT 1 FROM reservation WHERE id=:r FOR UPDATE", {"r": rid})):
        t, box = _handle_thread(engine, rid, at(day, 19, 16))
        t.join(2)
        finished = not t.is_alive()
        status_during, vio_during, _ = _counts(engine, rid)
    t.join(15)  # 鎖失效且 handle 卡住時，放開後仍會跑完，不讓整套測試卡住
    assert finished, "reservation 被占住時應以 SKIP LOCKED 略過而不是等待"
    assert "error" not in box, box.get("error")
    assert (status_during, vio_during) == ("confirmed", 0)
