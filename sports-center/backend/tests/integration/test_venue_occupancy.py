"""Story 5.9：公開的即時在場人數 `GET /api/v1/venues/occupancy`。"""
import pytest
from sqlalchemy import text

from tests.integration.test_auto_exit import add_entry, at, tick
from tests.integration.test_entry_scan import base, give, scan
from tests.integration.test_ticket_types import client, env  # noqa: F401  (env 為 fixture)
from tests.integration.test_venue_capacity import fill

pytestmark = pytest.mark.integration
URL = "/api/v1/venues/occupancy"


def test_訪客查詢_列出健身房與泳池_依id且欄位正確(env):
    app, engine, ids, no, fd = base(env)
    fill(engine, ids, "健身房", 3)
    res = client(app, "guest").get(URL)
    assert res.status_code == 200
    assert res.json() == [
        {"venue_id": ids["健身房"], "name": "健身房", "current": 3, "capacity": 10},
        {"venue_id": ids["泳池"], "name": "泳池", "current": 0, "capacity": 10},
    ]
    assert [r["venue_id"] for r in res.json()] == sorted(ids[n] for n in ("健身房", "泳池"))


def test_預約制與非開放的入場制場地不出現(env):
    app, engine, ids, no, fd = base(env)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status='maintenance' WHERE id=:v"), {"v": ids["泳池"]})
    res = client(app, "guest").get(URL)
    assert [r["name"] for r in res.json()] == ["健身房"]
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status='disabled' WHERE id=:v"), {"v": ids["健身房"]})
    assert client(app, "guest").get(URL).json() == []


@pytest.mark.rule("R4")
def test_入場後立即加一_離場後立即減一(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, kind="monthly", remaining=None)
    guest = client(app, "guest")

    def current():
        return next(r["current"] for r in guest.get(URL).json() if r["venue_id"] == ids["健身房"])

    assert current() == 0
    assert scan(fd, ids["健身房"], no).status_code == 201
    assert current() == 1
    res = fd.post(f"/api/v1/venues/{ids['健身房']}/exit-scan", json={"member_no": no})
    assert res.status_code == 200
    assert current() == 0


@pytest.mark.rule("R15")
def test_閉館自動離場後歸零(env):
    app, engine, ids, no, fd = base(env)
    for i in range(2):
        add_entry(engine, ids, "健身房", i, at(5, 19))
    guest = client(app, "guest")
    assert next(r["current"] for r in guest.get(URL).json() if r["name"] == "健身房") == 2
    tick(engine, at(5, 22))
    assert all(r["current"] == 0 for r in guest.get(URL).json())


@pytest.mark.parametrize("who", ["member", "front_desk", "coach", "ops_manager", "sys_admin"])
def test_各身分皆可查詢(env, who):
    app, *_ = env
    assert client(app, who).get(URL).status_code == 200
