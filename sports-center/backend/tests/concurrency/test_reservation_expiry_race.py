"""Story 4.8：逾時取消 job 與付款並行，只會「已確認＋有帳」或「已取消＋無帳」。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from app.platform.scheduler import run_due_jobs
from tests.integration.test_reservations import at, client, env, seed_reservation  # noqa: F401

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R16")]
PAY = "/api/v1/payments"
ROUNDS = 8


def test_job與付款並行_不會取消卻有帳(env):
    app, engine = env
    c = client(app, "m@x.com")
    # 每輪誰先拿到鎖不固定，故只斷言不變量，不要求兩種結果都出現
    for i in range(ROUNDS):
        day = f"2026-11-{10 + i:02d}"
        seed_reservation(engine, "m@x.com", "羽球場A", day, 14, status="pending_payment", deadline=at(day, 10))
        with engine.connect() as conn:
            rid = conn.execute(text("SELECT max(id) FROM reservation")).scalar_one()
        app.state.clock = FixedClock(at("2026-11-05", 10))
        barrier = Barrier(2)

        def pay():
            barrier.wait()
            return c.post(PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": f"k{i}"})

        def job():
            barrier.wait()
            # job 的「現在」晚於期限；付款用 app 時鐘（期限前），故付款端仍可能成功，兩者競爭同一預約
            return run_due_jobs(at(day, 10), engine)

        with ThreadPoolExecutor(2) as pool:
            fp, fj = pool.submit(pay), pool.submit(job)
            res, _ = fp.result(), fj.result()
        with engine.connect() as conn:
            status = conn.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()
            pays = conn.execute(text("SELECT count(*) FROM payment WHERE source_id=:i"), {"i": rid}).scalar_one()
        assert (status, pays) in {("confirmed", 1), ("cancelled", 0)}, (status, pays, res.text)
        # 付款成功 ⇔ 已確認；job 先取消則付款因狀態不符被拒（付款時鐘在期限前，不會是 PAYMENT_DEADLINE_PASSED）
        if status == "confirmed":
            assert res.status_code == 200, res.text
        else:
            assert res.status_code == 422, res.text
            assert res.json()["error"]["code"] == "RESERVATION_NOT_PAYABLE", res.text
