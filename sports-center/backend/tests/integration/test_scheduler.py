import threading
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import column, select, table, text, update
from sqlalchemy.orm import Session

from app.platform.scheduler import (
    ADVISORY_LOCK_KEY,
    PLACEHOLDER_JOB_NAMES,
    Job,
    JobRegistry,
    lock_due_rows,
    registry,
    run_due_jobs,
)

pytestmark = pytest.mark.integration
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))
TABLE = "scheduler_probe"
probe_t = table(TABLE, column("id"), column("status"))


@pytest.fixture
def probe(migrated_engine):
    """測試專用暫存業務表（不走 migration）：id、status（pending／done）。teardown 刪除。"""
    with migrated_engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLE}"))
        conn.execute(text(f"CREATE TABLE {TABLE} (id int primary key, status text not null)"))
        conn.execute(text(f"INSERT INTO {TABLE} VALUES (1,'pending'),(2,'pending'),(3,'pending')"))
    yield migrated_engine
    with migrated_engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLE}"))


def statuses(engine) -> dict[int, str]:
    with engine.connect() as conn:
        return dict(conn.execute(text(f"SELECT id, status FROM {TABLE} ORDER BY id")).all())


def _find_due(session: Session, now):
    return [r[0] for r in session.execute(text(f"SELECT id FROM {TABLE} WHERE status='pending' ORDER BY id"))]


def make_registry(handle) -> JobRegistry:
    reg = JobRegistry()
    reg.register(Job("probe", _find_due, handle))
    return reg


def mark_done(session: Session, item, now) -> None:
    # 鎖內重新檢查狀態：查不到（已處理或被別人鎖住）就直接返回
    row = session.execute(
        lock_due_rows(select(probe_t.c.id).where(probe_t.c.id == item, probe_t.c.status == "pending"))
    ).first()
    if row is None:
        return
    session.execute(update(probe_t).where(probe_t.c.id == item).values(status="done"))


def test_each_item_has_own_transaction(probe):
    def handle(session, item, now):
        mark_done(session, item, now)
        if item == 2:
            raise RuntimeError("boom")

    result = run_due_jobs(NOW, probe, make_registry(handle))
    assert statuses(probe) == {1: "done", 2: "pending", 3: "done"}
    assert (result.jobs[0].processed, result.jobs[0].failed) == (2, 1)
    assert not result.skipped


def test_idempotent_second_run_has_no_effect(probe):
    reg = make_registry(mark_done)
    first = run_due_jobs(NOW, probe, reg)
    assert first.jobs[0].processed == 3
    second = run_due_jobs(NOW, probe, reg)
    assert (second.jobs[0].processed, second.jobs[0].failed) == (0, 0)
    assert statuses(probe) == {1: "done", 2: "done", 3: "done"}


def test_advisory_lock_makes_second_tick_skip(probe):
    entered, release = threading.Event(), threading.Event()
    calls = []

    def slow_handle(session, item, now):
        calls.append(item)
        entered.set()
        release.wait(timeout=10)
        mark_done(session, item, now)

    first_result = []
    t = threading.Thread(target=lambda: first_result.append(run_due_jobs(NOW, probe, make_registry(slow_handle))))
    t.start()
    try:
        assert entered.wait(timeout=10)
        second = run_due_jobs(NOW, probe, make_registry(mark_done))
        assert second.skipped and second.jobs == []
    finally:
        release.set()
        t.join(timeout=20)
    assert not first_result[0].skipped
    assert statuses(probe) == {1: "done", 2: "done", 3: "done"}


def test_lock_released_after_tick(probe):
    run_due_jobs(NOW, probe, make_registry(mark_done))
    with probe.connect() as conn:
        assert conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": ADVISORY_LOCK_KEY}).scalar()
        conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": ADVISORY_LOCK_KEY})


def test_skip_locked_each_row_handled_once(probe, independent_connections):
    a, b = independent_connections(2)
    stmt = lock_due_rows(select(probe_t.c.id).order_by(probe_t.c.id))
    got_a = {r[0] for r in a.execute(stmt)}  # A 的交易未結束，持有全部列的鎖
    got_b = {r[0] for r in b.execute(stmt)}  # B 全部略過
    assert got_a == {1, 2, 3}
    assert got_b == set()
    a.rollback()
    b.rollback()


def test_default_registry_has_three_placeholder_jobs(probe):
    assert tuple(j.name for j in registry.jobs()) == (*PLACEHOLDER_JOB_NAMES, "mark_no_show", "cancel_waitlist_at_cutoff", "expire_pending_enrollments", "promote_waitlist_sweep")  # 7.1、8.4、8.6 起 app.main 多註冊 job
    result = run_due_jobs(NOW, probe)
    assert [(j.name, j.processed, j.failed) for j in result.jobs] == [(n, 0, 0) for n in (*PLACEHOLDER_JOB_NAMES, "mark_no_show", "cancel_waitlist_at_cutoff", "expire_pending_enrollments", "promote_waitlist_sweep")]


def test_duplicate_job_name_rejected():
    reg = JobRegistry()
    reg.register(Job("x", _find_due, mark_done))
    with pytest.raises(ValueError):
        reg.register(Job("x", _find_due, mark_done))
