"""Story 4.9：同一預約並行點交只有一個成功，另一個得 RESERVATION_NOT_CONFIRMED。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_reservations import at, client, env, seed_reservation  # noqa: F401

pytestmark = pytest.mark.concurrency
DAY = "2026-11-05"


def test_並行點交只有一個成功(env):
    app, engine = env
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 19)
    with engine.connect() as conn:
        rid = conn.execute(text("SELECT id FROM reservation")).scalar_one()
    app.state.clock = FixedClock(at(DAY, 19))
    barrier = Barrier(2)
    clients = [client(app, "front_desk"), client(app, "front_desk")]

    def go(c):
        barrier.wait()
        return c.post(f"/api/v1/reservations/{rid}/check-in")

    with ThreadPoolExecutor(2) as pool:
        results = [f.result() for f in [pool.submit(go, c) for c in clients]]
    codes = sorted(r.status_code for r in results)
    assert codes == [200, 422], [r.text for r in results]
    bad = next(r for r in results if r.status_code == 422)
    assert bad.json()["error"]["code"] == "RESERVATION_NOT_CONFIRMED"
    assert bad.json()["error"]["details"]["reservation_status"] == "in_use"
