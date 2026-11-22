"""Story 6.2（R8、R6）：取消場地預約的並行正確性。

做法比照 test_payment_refund_race.py：Barrier 同步起跑、FixedClock、加大連線池的獨立 engine、
每個執行緒各自呼叫入口 Service（各自 `open_uow`）、只斷言不變量，並印出成功／失敗／耗時報告表。
(a) 同一筆 confirmed 被多執行緒同時取消：恰一個成功、恰一筆退款列。
(b) 同一筆 pending_payment 同時付款與取消（NOW 在全額退款期限內）：不死結、最終 cancelled、付款合計 − 退款合計 = 0。
   付款鎖 member → venue → reservation；若取消改成 venue → member，兩者會互相等待而死結（重複多回合以提高命中率）。
"""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, text

import app.main  # noqa: F401  註冊錯誤碼
from app.modules.booking import service as booking
from app.modules.booking.payable import ReservationSource
from app.modules.payments import service as payments
from app.modules.payments.source import register_source, unregister_source
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8"), pytest.mark.rule("R6")]
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)  # 使用日 11/10 前，全額退款期限內
N = 10
ROUNDS = 10

_report: list[tuple[str, int, int, float]] = []


def record(request, name: str, ok: int, fail: int, secs: float) -> None:
    _report.append((name, ok, fail, secs))
    request.node.user_properties.append(("R8_" + name, f"成功={ok} 失敗={fail} 耗時={secs:.2f}s"))


@pytest.fixture(scope="module", autouse=True)
def _print_report(request):
    yield
    capman = request.config.pluginmanager.getplugin("capturemanager")
    if capman is None or not _report:
        return
    lines = ["", "【R8 取消預約並行測試報告】", f"{'情境':<44}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<44}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


@pytest.fixture
def world(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    pool = create_engine(test_database_url, pool_size=N * 4, max_overflow=N * 4, pool_pre_ping=True)
    register_source("reservation", ReservationSource())
    with migrated_engine.begin() as c:
        m = c.execute(text(
            "INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com','h') RETURNING id"
        )).scalar_one()
        staff = c.execute(text(
            "INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd','h') RETURNING id"
        )).scalar_one()
        court = c.execute(text(
            "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
            "VALUES ('羽球場','羽球','reservation',4,'06:00','22:00','open',now()) RETURNING id"
        )).scalar_one()
    w = {"engine": migrated_engine, "pool": pool, "member": m, "staff": staff, "court": court, "n": 0}
    yield w
    pool.dispose()
    unregister_source("reservation")
    truncate_business_tables(migrated_engine)


def add_reservation(w, status: str) -> int:
    """建立一筆 200 元的預約（不同回合用不同小時避免 EXCLUDE 衝突）；confirmed 同時寫一筆付款列。"""
    w["n"] += 1
    hour = 6 + w["n"]  # 7～16 點
    with w["engine"].begin() as c:
        rid = c.execute(text(
            "INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
            "VALUES (:m,:v,'2026-11-10',make_timestamptz(2026,11,10,:h,0,0,'Asia/Taipei'),make_timestamptz(2026,11,10,:h2,0,0,'Asia/Taipei'),"
            ":st,200,'2026-11-09 00:00+08',now()) RETURNING id"
        ), {"m": w["member"], "v": w["court"], "h": hour, "h2": hour + 1, "st": status}).scalar_one()
        if status == "confirmed":
            c.execute(text(
                "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                "VALUES (:m,'reservation',:s,200,'payment','online_sim',:k,now())"
            ), {"m": w["member"], "s": rid, "k": f"seed-{rid}"})
    return rid


def totals(w, rid: int) -> tuple[int, int]:
    with w["engine"].connect() as c:
        return tuple(
            c.execute(text(
                "SELECT coalesce(sum(amount),0) FROM payment WHERE source_type='reservation' AND source_id=:i AND type=:t"
            ), {"i": rid, "t": t}).scalar_one()
            for t in ("payment", "refund")
        )


def refund_rows(w, rid: int) -> int:
    with w["engine"].connect() as c:
        return c.execute(text(
            "SELECT count(*) FROM payment WHERE source_type='reservation' AND source_id=:i AND type='refund'"
        ), {"i": rid}).scalar_one()


def status_of(w, rid: int) -> str:
    with w["engine"].connect() as c:
        return c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()


def run(jobs: list) -> list:
    """同時起跑；DomainError 轉成錯誤碼，其餘例外（含死結）原樣拋出使測試失敗。"""
    barrier = Barrier(len(jobs))

    def go(job):
        barrier.wait()
        try:
            job()
            return "ok"
        except DomainError as e:
            return e.code

    with ThreadPoolExecutor(len(jobs)) as ex:
        return list(ex.map(go, jobs))


def test_同一筆已確認預約同時取消_恰一個成功_恰一筆退款(world, request):
    w = world
    rid = add_reservation(w, "confirmed")
    clock = FixedClock(NOW)
    member, staff = Principal("member", w["member"]), Principal("staff", w["staff"], "front_desk")
    jobs = [
        (lambda p=(staff if i % 2 else member): booking.cancel_reservation(w["pool"], clock, p, rid)) for i in range(N)
    ]
    start = time.perf_counter()
    results = run(jobs)
    secs = time.perf_counter() - start
    assert Counter(results) == {"ok": 1, "RESERVATION_NOT_CANCELLABLE": N - 1}, Counter(results)
    assert status_of(w, rid) == "cancelled"
    assert refund_rows(w, rid) == 1
    assert totals(w, rid) == (200, 200)
    record(request, f"confirmed {N}執行緒同時取消", 1, N - 1, secs)


def test_待繳費預約同時付款與取消_不死結_最終已取消_付款減退款為零(world, request):
    w = world
    clock = FixedClock(NOW)
    member, staff = Principal("member", w["member"]), Principal("staff", w["staff"], "front_desk")
    ok_total = fail_total = 0
    start = time.perf_counter()
    for r in range(ROUNDS):
        rid = add_reservation(w, "pending_payment")
        jobs = [
            (lambda k=k: payments.pay_online(w["pool"], clock, member, "reservation", rid, "success", f"r{r}-pay{k}"))
            for k in range(N // 2)
        ] + [
            (lambda p=(staff if k % 2 else member): booking.cancel_reservation(w["pool"], clock, p, rid))
            for k in range(N // 2)
        ]
        results = run(jobs)
        pay_res, cancel_res = results[: N // 2], results[N // 2 :]
        assert Counter(cancel_res)["ok"] == 1, (r, Counter(cancel_res))
        assert set(cancel_res) <= {"ok", "RESERVATION_NOT_CANCELLABLE"}, (r, Counter(cancel_res))
        assert Counter(pay_res)["ok"] <= 1 and set(pay_res) <= {"ok", "ALREADY_PAID", "RESERVATION_NOT_PAYABLE"}, (r, Counter(pay_res))
        assert status_of(w, rid) == "cancelled"
        paid, refunded = totals(w, rid)
        assert paid - refunded == 0, (r, paid, refunded)
        assert refund_rows(w, rid) == (1 if paid else 0)
        ok_total += Counter(results)["ok"]
        fail_total += len(jobs) - Counter(results)["ok"]
    record(request, f"pending 付款×{N//2} 與取消×{N//2}（{ROUNDS}回合）", ok_total, fail_total, time.perf_counter() - start)
