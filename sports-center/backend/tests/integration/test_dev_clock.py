from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.platform.clock import FixedClock, OffsetClock, SystemClock
from app.platform.settings import Settings

pytestmark = pytest.mark.integration
TAIPEI = ZoneInfo("Asia/Taipei")
BASE = datetime(2026, 1, 1, 0, 0, tzinfo=TAIPEI)


def _make(env: str, **kw) -> TestClient:
    app = create_app(Settings(app_env=env, database_url=Settings().test_database_url, **kw))
    return TestClient(app)


def test_production_dev_route_is_404_and_clock_readonly():
    client = _make("production")
    res = client.post("/api/dev/clock", json={"action": "reset"})
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"
    assert type(client.app.state.clock) is SystemClock
    assert not any(p.startswith("/api/dev") for p in client.get("/openapi.json").json()["paths"])


@pytest.mark.parametrize("env", ["dev", "test", "demo"])
def test_set_advance_reset(env):
    client = _make(env)
    base = FixedClock(BASE)
    client.app.state.clock = OffsetClock(base)  # 以 FixedClock 為基準，結果可重現
    res = client.post("/api/dev/clock", json={"action": "set", "at": "2026-11-05T10:00:00+08:00"})
    assert res.status_code == 200
    res = client.post("/api/dev/clock", json={"action": "advance", "minutes": 90})
    assert res.json()["now"] == "2026-11-05T11:30:00+08:00"
    assert client.app.state.clock.now() == datetime(2026, 11, 5, 11, 30, tzinfo=TAIPEI)
    base.advance(timedelta(minutes=5))
    assert client.get("/api/dev/clock").json()["now"] == "2026-11-05T11:35:00+08:00"
    res = client.post("/api/dev/clock", json={"action": "reset"})
    assert res.json()["now"] == "2026-01-01T00:05:00+08:00"


@pytest.mark.parametrize(
    "body",
    [
        {"action": "set", "at": "2026-11-05T10:00:00"},  # 無時區
        {"action": "set"},
        {"action": "advance"},
        {"action": "bogus"},
    ],
)
def test_invalid_body_is_400_and_clock_unchanged(body):
    client = _make("dev")
    client.app.state.clock = OffsetClock(FixedClock(BASE))
    res = client.post("/api/dev/clock", json=body)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.app.state.clock.now() == BASE


def test_dev_openapi_contains_dev_routes():
    assert "/api/dev/clock" in _make("dev").get("/openapi.json").json()["paths"]
