from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.platform.clock import FixedClock, OffsetClock
from app.platform.scheduler import PLACEHOLDER_JOB_NAMES, TICK_INTERVAL_SECONDS, TICK_JOB_ID
from app.platform.settings import Settings

pytestmark = pytest.mark.integration
BASE = datetime(2026, 11, 5, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))


def _make(env: str) -> TestClient:
    return TestClient(create_app(Settings(app_env=env, database_url=Settings().test_database_url)))


def test_production_tick_is_404_but_scheduler_registered():
    client = _make("production")
    res = client.post("/api/dev/scheduler/tick")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"
    assert "/api/dev/scheduler/tick" not in client.get("/openapi.json").json()["paths"]
    job = client.app.state.scheduler.get_job(TICK_JOB_ID)
    assert job is not None
    assert job.trigger.interval.total_seconds() == TICK_INTERVAL_SECONDS


@pytest.mark.parametrize("env", ["dev", "test", "demo"])
def test_dev_tick_returns_job_results(env):
    client = _make(env)
    client.app.state.clock = OffsetClock(FixedClock(BASE))
    res = client.post("/api/dev/scheduler/tick")
    assert res.status_code == 200
    body = res.json()
    assert body["now"] == "2026-11-05T10:00:00+08:00"
    assert body["skipped"] is False
    assert [(j["name"], j["processed"], j["failed"]) for j in body["jobs"]] == [
        (n, 0, 0) for n in (*PLACEHOLDER_JOB_NAMES, "mark_no_show", "cancel_waitlist_at_cutoff", "expire_pending_enrollments", "promote_waitlist_sweep")  # 7.1、8.4、8.6 起多註冊 job
    ]
    assert "/api/dev/scheduler/tick" in client.get("/openapi.json").json()["paths"]
