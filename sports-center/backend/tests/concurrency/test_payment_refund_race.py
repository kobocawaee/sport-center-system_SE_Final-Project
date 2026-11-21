"""Story 6.1（R8）：同一來源的並行退款，由 `lock_for_refund` 的鎖保證合計不超過付款。

做法比照 test_entry_race.py：Barrier 同步起跑、FixedClock、加大連線池的獨立 engine、
每個執行緒各自 `open_uow` 呼叫 `refund`、只斷言不變量，並印出成功／失敗／耗時報告表。
真實來源：已確認的預約（含 member → venue → reservation 鎖鏈）與有效票券（member → member_ticket）。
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
from app.modules.access.payable import MemberTicketSource
from app.modules.booking.payable import ReservationSource
from app.modules.payments.service import refund
from app.modules.payments.source import register_source, unregister_source
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.uow import open_uow
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8"), pytest.mark.rule("R6")]
NOW = datetime(2026, 11, 16, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))
PAID = 500
N = 20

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
    lines = ["", "【R8 退款並行測試報告】", f"{'情境':<40}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<40}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


@pytest.fixture
def world(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    engine = create_engine(test_database_url, pool_size=N * 2, max_overflow=N * 2, pool_pre_ping=True)
    register_source("reservation", ReservationSource())
    register_source("member_ticket", MemberTicketSource())
    with migrated_engine.begin() as c:
        m = c.execute(text(
            "INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com','h') RETURNING id"
        )).scalar_one()
        staff = c.execute(text(
            "INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd','h') RETURNING id"
        )).scalar_one()
        court = c.execute(text(
            "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) VALUES ('羽球場','羽球','reservation',4,'06:00','22:00','open',now()) RETURNING id"
        )).scalar_one()
        gym = c.execute(text(
            "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
            "VALUES ('健身房','健身','entry',60,'06:00','22:00','open',now()) RETURNING id"
        )).scalar_one()
        tt = c.execute(text(
            "INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
            "VALUES ('10次卡',:v,'punch_card',10,90,500,'active',now()) RETURNING id"
        ), {"v": gym}).scalar_one()
    w = {"engine": migrated_engine, "pool": engine, "member": m, "staff": staff, "court": court, "gym": gym, "tt": tt}
    yield w
    engine.dispose()
    unregister_source("reservation")
    unregister_source("member_ticket")
    truncate_business_tables(migrated_engine)


def add_source(w, source_type: str) -> int:
    """建立一個已付款 500 的來源，回傳 source_id。"""
    with w["engine"].begin() as c:
        if source_type == "reservation":
            sid = c.execute(text(
                "INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
                "VALUES (:m,:v,'2026-11-20','2026-11-20 14:00+08','2026-11-20 15:00+08','confirmed',500,'2026-11-18 00:00+08',now()) RETURNING id"
            ), {"m": w["member"], "v": w["court"]}).scalar_one()
        else:
            sid = c.execute(text(
                "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,status,amount_payable,created_at) "
                "VALUES (:m,:t,:v,'punch_card',10,10,'2026-11-01','2026-12-31','active',500,now()) RETURNING id"
            ), {"m": w["member"], "t": w["tt"], "v": w["gym"]}).scalar_one()
        c.execute(text(
            "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
            "VALUES (:m,:st,:sid,500,'payment','online_sim',:k,now())"
        ), {"m": w["member"], "st": source_type, "sid": sid, "k": f"{source_type}-{sid}"})
    return sid


def race(w, source_type: str, sid: int, amounts: list[int], staff_every: int = 2) -> list:
    """多執行緒同時退款；回傳每個執行緒的 'ok' 或錯誤碼（非 DomainError 的例外原樣重拋，視為失敗）。"""
    barrier = Barrier(len(amounts))
    clock = FixedClock(NOW)

    def go(i: int):
        actor = Principal("staff", w["staff"], "front_desk") if i % staff_every == 0 else Principal("member", w["member"])
        barrier.wait()
        try:
            with open_uow(w["pool"], clock) as uow:
                refund(uow, actor, source_type, sid, amounts[i])
            return "ok"
        except DomainError as e:
            return e.code

    with ThreadPoolExecutor(len(amounts)) as ex:
        return list(ex.map(go, range(len(amounts))))


def totals(w, source_type: str, sid: int) -> tuple[int, int]:
    with w["engine"].connect() as c:
        return tuple(
            c.execute(text(
                "SELECT coalesce(sum(amount),0) FROM payment WHERE source_type=:st AND source_id=:sid AND type=:t"
            ), {"st": source_type, "sid": sid, "t": t}).scalar_one()
            for t in ("payment", "refund")
        )


@pytest.mark.parametrize("source_type", ["reservation", "member_ticket"])
def test_同來源多執行緒各退剩餘全額_恰一個成功(world, request, source_type):
    sid = add_source(world, source_type)
    start = time.perf_counter()
    results = race(world, source_type, sid, [PAID] * N)
    secs = time.perf_counter() - start
    assert Counter(results) == {"ok": 1, "REFUND_EXCEEDS_PAYMENT": N - 1}, Counter(results)
    paid, refunded = totals(world, source_type, sid)
    assert refunded == PAID <= paid
    record(request, f"{source_type} {N}執行緒各退全額", 1, N - 1, secs)


@pytest.mark.parametrize("source_type", ["reservation", "member_ticket"])
def test_同來源多筆部分退款_合計不超過付款(world, request, source_type):
    """20 個執行緒各退 100：只有 5 個能成功（合計 500），不得超過。"""
    sid = add_source(world, source_type)
    start = time.perf_counter()
    results = race(world, source_type, sid, [100] * N)
    secs = time.perf_counter() - start
    assert Counter(results) == {"ok": 5, "REFUND_EXCEEDS_PAYMENT": N - 5}, Counter(results)
    paid, refunded = totals(world, source_type, sid)
    assert refunded == paid == PAID
    record(request, f"{source_type} {N}執行緒各退100", 5, N - 5, secs)
