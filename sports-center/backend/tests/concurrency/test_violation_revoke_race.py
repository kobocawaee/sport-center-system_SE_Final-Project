"""Story 7.3：撤銷違規的並行正確性（鎖順序 member → violation → suspension，與記點一致）。

(a) 同一筆違規同時被撤銷兩次：恰一次成功，其餘 409 `ALREADY_REVOKED`。
(b) 撤銷與未到場記點同時發生在同一會員（原本 2 點）：不死結；無論誰先，最終點數都是 2、且不得留下「未取消的停權」
    （記點先 → 達 3 點停權，再被撤銷取消；撤銷先 → 只有 2 點不停權）。
(c) 鎖有效：另一條連線用 `FOR NO KEY UPDATE` 占住會員列（只擋 `lock_member`，不擋外鍵檢查），撤銷與 `revoke_by_source`
    都必須被擋住，放開後才完成；等待有逾時，鎖失效時是測試失敗而不是卡住；佔鎖的連線一律 rollback。
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.booking.no_show_job import NO_SHOW_JOB
from app.modules.compliance import public as compliance
from app.modules.compliance import service as compliance_service
from app.modules.identity.notification_service import NotificationService
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.notify import register_notifier
from app.platform.uow import UnitOfWork
from tests.concurrency.test_no_show_race import _holding, _rid, _spawn
from tests.integration.test_reservations import NOW, at, env, mid, seed_reservation  # noqa: F401  env 為 fixture

pytestmark = pytest.mark.concurrency
ROUNDS = 8


def _staff(engine):
    with engine.connect() as c:
        return Principal("staff", c.execute(text("SELECT id FROM staff WHERE username='front_desk'")).scalar_one(), "front_desk")


def _reset(engine):
    with engine.begin() as c:
        c.execute(text("DELETE FROM notification"))
        c.execute(text("DELETE FROM suspension"))
        c.execute(text("DELETE FROM violation"))


def _seed_violations(engine, m, n, created_at):
    ids = []
    with engine.begin() as c:
        for i in range(n):
            ids.append(c.execute(
                text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',:s,'no_show',:at) RETURNING id"),
                {"m": m, "s": 900 + i, "at": created_at},
            ).scalar_one())
    return ids


def _revoke(engine, vid, now=NOW):
    return compliance_service.revoke_violation(engine, FixedClock(now), _staff(engine), vid, "申訴成立")


def test_a_同一筆違規同時撤銷兩次_恰一次成功_其餘409(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    for i in range(ROUNDS):
        _reset(engine)
        (vid,) = _seed_violations(engine, m, 1, at("2026-11-01", 9))
        barrier = Barrier(2)

        def work():
            barrier.wait()
            try:
                return _revoke(engine, vid)["revoked"]
            except DomainError as exc:
                return exc.code

        with ThreadPoolExecutor(2) as pool:
            results = sorted(str(f.result()) for f in [pool.submit(work), pool.submit(work)])  # 死結會在此拋錯
        assert results == ["ALREADY_REVOKED", "True"], (i, results)
        with engine.connect() as c:
            assert c.execute(text("SELECT revoked FROM violation WHERE id=:v"), {"v": vid}).scalar_one() is True


def test_b_撤銷與未到場記點同時發生_不死結_最終點數與停權一致(env):
    app, engine = env
    register_notifier(NotificationService())
    m = mid(engine, "m@x.com")
    outcomes = set()
    for i in range(ROUNDS):
        day = f"2026-11-{10 + i:02d}"
        _reset(engine)
        v1, _v2 = _seed_violations(engine, m, 2, at(day, 1))
        seed_reservation(engine, "m@x.com", "羽球場A", day, 19)
        rid = _rid(engine)
        now = at(day, 19, 16)
        barrier = Barrier(2)

        def do_revoke():
            barrier.wait()
            _revoke(engine, v1, now)

        def do_no_show():
            barrier.wait()
            with Session(engine) as session, session.begin():
                NO_SHOW_JOB.handle(session, rid, now)

        with ThreadPoolExecutor(2) as pool:
            for f in [pool.submit(do_revoke), pool.submit(do_no_show)]:
                f.result()  # 任一條拋錯（含死結）都會在此失敗
        with Session(engine) as session, session.begin():
            points = compliance.points(UnitOfWork(session, now), m)
        with engine.connect() as c:
            sus = [dict(r) for r in c.execute(text("SELECT cancelled FROM suspension")).mappings()]
        assert points == 2, (i, points)
        assert all(s["cancelled"] for s in sus), (i, sus, "不得留下未取消的停權（只有 2 點）")
        outcomes.add(len(sus))
    assert outcomes <= {0, 1}


def _blocked_then_done(engine, m, work, check_untouched, check_done):
    with _holding(engine, ("SELECT 1 FROM member WHERE id = :m FOR NO KEY UPDATE", {"m": m})):
        t, box = _spawn(work)
        t.join(2)
        blocked = t.is_alive()
        check_untouched()
    t.join(15)
    assert blocked, "會員列被占住時，撤銷應被擋住（lock_member）"
    assert not t.is_alive() and "error" not in box, box.get("error")
    check_done()


def _state(engine, vid):
    with engine.connect() as c:
        return c.execute(text("SELECT revoked FROM violation WHERE id=:v"), {"v": vid}).scalar_one()


def test_c1_會員列被占住_撤銷必須等待_放開後完成(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    _reset(engine)
    (vid,) = _seed_violations(engine, m, 1, at("2026-11-01", 9))
    _blocked_then_done(
        engine, m, lambda: _revoke(engine, vid),
        lambda: _state(engine, vid) is False or pytest.fail("被擋住時不得已撤銷"),
        lambda: _state(engine, vid) is True or pytest.fail("放開後應完成撤銷"),
    )


def test_c2_會員列被占住_revoke_by_source也必須等待(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    _reset(engine)
    (vid,) = _seed_violations(engine, m, 1, at("2026-11-01", 9))
    actor = _staff(engine).id

    def work():
        with Session(engine) as session, session.begin():
            return compliance.revoke_by_source(UnitOfWork(session, NOW), "reservation", 900, actor, "點名更正")

    _blocked_then_done(
        engine, m, work,
        lambda: _state(engine, vid) is False or pytest.fail("被擋住時不得已撤銷"),
        lambda: _state(engine, vid) is True or pytest.fail("放開後應完成撤銷"),
    )
