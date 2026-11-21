"""Story 6.4（R8、R6）：停用場地的並行正確性。

做法比照 test_reservation_cancel_race.py：Barrier 同步起跑、FixedClock、加大連線池的獨立 engine、
每個執行緒各自呼叫入口 Service（各自 `open_uow`）、只斷言不變量，並印出成功／失敗／耗時報告表。
(a) 停用場地與多位會員同時預約同一場地：不死結；結束後該場地不會留下未來的 pending／confirmed 預約，
    或停用回 409 要求重新確認（兩者必居其一）。
(b) 停用場地與會員同時付款同一筆待繳費預約：不死結；最終預約為 cancelled，且付款合計 − 退款合計 = 0。
停用的鎖順序為 member → venue（與建立預約、付款相同）；若改成先鎖 venue 再鎖會員，會與上述流程互相等待而死結。
"""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, text

import app.main  # noqa: F401  註冊錯誤碼
from app.modules.booking import service as booking
from app.modules.booking.payable import ReservationSource
from app.modules.booking.schemas import ReservationCreate
from app.modules.payments import service as payments
from app.modules.payments.source import register_source, unregister_source
from app.modules.venues import service as venues
from app.modules.venues.schemas import VenueUpdate
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8"), pytest.mark.rule("R6")]
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
MEMBERS = 6
ROUNDS = 20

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
    lines = ["", "【R8 停用場地並行測試報告】", f"{'情境':<48}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<48}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


@pytest.fixture
def world(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    pool = create_engine(test_database_url, pool_size=MEMBERS * 4, max_overflow=MEMBERS * 4, pool_pre_ping=True)
    register_source("reservation", ReservationSource())
    with migrated_engine.begin() as c:
        members = [
            c.execute(text(
                "INSERT INTO member(name,birth_date,phone,email,password_hash) "
                "VALUES (:n,'2000-01-02',:p,:e,'h') RETURNING id"
            ), {"n": f"會員{i}", "p": f"09{i:08d}", "e": f"m{i}@x.com"}).scalar_one()
            for i in range(MEMBERS)
        ]
        staff = c.execute(text(
            "INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('admin','sys_admin','0','ad','h') RETURNING id"
        )).scalar_one()
        court = c.execute(text(
            "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
            "VALUES ('羽球場','羽球','reservation',4,'06:00','22:00','open',now()) RETURNING id"
        )).scalar_one()
        for tt in ("weekday", "holiday"):
            c.execute(text(
                "INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) VALUES (:v,:tt,200,'2026-01-01',now())"
            ), {"v": court, "tt": tt})
    w = {"engine": migrated_engine, "pool": pool, "members": members, "staff": staff, "court": court}
    yield w
    pool.dispose()
    unregister_source("reservation")
    truncate_business_tables(migrated_engine)


def reset(w) -> None:
    """每回合前：清掉預約與通知、場地改回開放（付款帳本不可刪，以預約 id 區分各回合）。"""
    with w["engine"].begin() as c:
        c.execute(text("DELETE FROM notification"))
        c.execute(text("DELETE FROM reservation"))
        c.execute(text("UPDATE venue SET status='open' WHERE id=:v"), {"v": w["court"]})


def add_reservation(w, member: int, day: str, hour: int, status: str) -> int:
    start = datetime(2026, 11, int(day[-2:]), hour, tzinfo=TZ)
    with w["engine"].begin() as c:
        rid = c.execute(text(
            "INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
            "VALUES (:m,:v,:d,:s,:e,:st,200,:dl,now()) RETURNING id"
        ), {"m": member, "v": w["court"], "d": day, "s": start, "e": start + timedelta(hours=1), "st": status,
            "dl": start - timedelta(hours=1)}).scalar_one()
        if status == "confirmed":
            c.execute(text(
                "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                "VALUES (:m,'reservation',:s,200,'payment','online_sim',:k,now())"
            ), {"m": member, "s": rid, "k": f"seed-{rid}"})
    return rid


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


def close_venue(w, clock):
    admin = Principal("staff", w["staff"], "sys_admin")
    return lambda: venues.update_venue(
        w["pool"], clock, admin, w["court"], VenueUpdate(status="maintenance", confirm=True)
    )


def scalar(w, sql, **p):
    with w["engine"].connect() as c:
        return c.execute(text(sql), p).scalar_one()


def test_停用與多位會員同時預約同一場地_不死結_不留未來有效預約或回409(world, request):
    w = world
    clock = FixedClock(NOW)
    ok_total = fail_total = 0
    outcomes = Counter()
    start = time.perf_counter()
    for r in range(ROUNDS):
        reset(w)
        for i, m in enumerate(w["members"][: MEMBERS // 2]):  # 前一半會員在該場地已有未來預約（停用會先鎖到他們）；後一半沒有
            add_reservation(w, m, "2026-11-08", 8 + i, "confirmed" if i % 2 else "pending_payment")

        def member_flow(m: int, h: int, r=r):
            """預約 →（成功才）付款 → 取消自己的預約：每一步都是 member → venue 順序的寫入；只回傳預約這一步的結果。"""
            p = Principal("member", m)
            row = booking.create_reservation(
                w["pool"], clock, m, ReservationCreate(venue_id=w["court"], start_at=datetime(2026, 11, 6, h, tzinfo=TZ), hours=1)
            )
            for step in (
                lambda: payments.pay_online(w["pool"], clock, p, "reservation", row["id"], "success", f"c{r}-{m}"),
                lambda: booking.cancel_reservation(w["pool"], clock, p, row["id"]),
            ):
                try:
                    step()
                except DomainError:
                    pass  # 已被停用取消等：正常

        creators = [(lambda m=m, h=h: member_flow(m, h)) for m, h in zip(w["members"], range(8, 8 + MEMBERS))]
        results = run([close_venue(w, clock)] + creators)
        admin_res, create_res = results[0], results[1:]
        assert admin_res in ("ok", "VENUE_HAS_FUTURE_RESERVATIONS"), (r, results)
        assert set(create_res) <= {"ok", "VENUE_CLOSED"}, (r, create_res)
        active = scalar(
            w, "SELECT count(*) FROM reservation WHERE venue_id=:v AND start_at > :n AND status IN ('pending_payment','confirmed')",
            v=w["court"], n=NOW,
        )
        status = scalar(w, "SELECT status FROM venue WHERE id=:v", v=w["court"])
        if admin_res == "ok":
            assert status == "maintenance" and active == 0, (r, results, status, active)
        else:  # 需要重新確認：場地仍開放、沒有半套取消（會員自己取消後 active 可能為 0）
            assert status == "open", (r, results, status, active)
        outcomes[admin_res] += 1
        ok_total += Counter(results)["ok"]
        fail_total += len(results) - Counter(results)["ok"]
    assert outcomes["ok"] + outcomes["VENUE_HAS_FUTURE_RESERVATIONS"] == ROUNDS
    record(request, f"停用×1 與預約×{MEMBERS}（{ROUNDS}回合）", ok_total, fail_total, time.perf_counter() - start)


def test_停用與會員同時付款同一筆待繳費預約_不死結_最終已取消_付款減退款為零(world, request):
    w = world
    clock = FixedClock(NOW)
    member = w["members"][0]
    ok_total = fail_total = 0
    start = time.perf_counter()
    for r in range(ROUNDS):
        reset(w)
        rid = add_reservation(w, member, "2026-11-07", 14, "pending_payment")
        payer = Principal("member", member)
        jobs = [close_venue(w, clock)] + [
            (lambda k=k: payments.pay_online(w["pool"], clock, payer, "reservation", rid, "success", f"r{r}-pay{k}"))
            for k in range(3)
        ]
        results = run(jobs)
        assert results[0] == "ok", (r, results)
        assert set(results[1:]) <= {"ok", "ALREADY_PAID", "RESERVATION_NOT_PAYABLE"}, (r, results)
        assert Counter(results[1:])["ok"] <= 1, (r, results)
        assert scalar(w, "SELECT status FROM reservation WHERE id=:i", i=rid) == "cancelled"
        assert scalar(w, "SELECT cancel_reason FROM reservation WHERE id=:i", i=rid) == "venue_closed"
        paid = scalar(w, "SELECT coalesce(sum(amount),0) FROM payment WHERE source_type='reservation' AND source_id=:i AND type='payment'", i=rid)
        refunded = scalar(w, "SELECT coalesce(sum(amount),0) FROM payment WHERE source_type='reservation' AND source_id=:i AND type='refund'", i=rid)
        assert paid - refunded == 0, (r, paid, refunded)
        assert scalar(w, "SELECT status FROM venue WHERE id=:v", v=w["court"]) == "maintenance"
        ok_total += Counter(results)["ok"]
        fail_total += len(jobs) - Counter(results)["ok"]
    record(request, f"停用×1 與付款×3（{ROUNDS}回合）", ok_total, fail_total, time.perf_counter() - start)
