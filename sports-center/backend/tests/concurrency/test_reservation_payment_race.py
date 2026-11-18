"""Story 4.7：預約付款的並行正確性與鎖順序（member → venue → reservation）。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text

from tests.integration.test_reservations import at, client, env, mid, vid  # noqa: F401

pytestmark = pytest.mark.concurrency
PAY = "/api/v1/payments"
ROUNDS = 6


def test_同預約不同key並行付款_恰一成功(env):
    app, engine = env
    c = client(app, "m@x.com")
    rid = c.post("/api/v1/reservations", json={"venue_id": vid(engine, "羽球場A"), "start_at": at("2026-11-06", 10).isoformat(), "hours": 1}).json()["id"]
    barrier = Barrier(4)

    def go(k):
        barrier.wait()
        return c.post(PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": k})

    with ThreadPoolExecutor(4) as pool:
        res = list(pool.map(go, ["A", "B", "C", "D"]))
    assert sorted(r.status_code for r in res) == [200, 409, 409, 409]
    assert all(r.json()["error"]["code"] == "ALREADY_PAID" for r in res if r.status_code == 409)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM payment")).scalar_one() == 1


def test_同會員並行付款與新預約_無死結(env):
    """付款（鎖 member→venue→reservation）與建立預約（同順序）同時進行，雙方都成功、無 500。"""
    app, engine = env
    c = client(app, "m@x.com")
    venue = vid(engine, "羽球場A")
    for i in range(ROUNDS):
        day = f"2026-11-{6 + i:02d}"
        rid = c.post("/api/v1/reservations", json={"venue_id": venue, "start_at": at(day, 10).isoformat(), "hours": 1}).json()["id"]
        barrier = Barrier(2)

        def pay():
            barrier.wait()
            return c.post(PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": f"k{i}"})

        def book():
            barrier.wait()
            return c.post("/api/v1/reservations", json={"venue_id": venue, "start_at": at(day, 15).isoformat(), "hours": 1})

        with ThreadPoolExecutor(2) as pool:
            fp, fb = pool.submit(pay), pool.submit(book)
            assert fp.result().status_code == 200, fp.result().text
            assert fb.result().status_code == 201, fb.result().text
