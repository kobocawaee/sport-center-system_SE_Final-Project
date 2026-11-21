"""Story 6.3（R8）：會員票券退費的並行正確性。

做法比照 test_reservation_cancel_race.py：Barrier 同步起跑、FixedClock、加大連線池的獨立 engine、
每個執行緒各自呼叫入口 Service（各自 `open_uow`）、只斷言不變量，並印出成功／失敗／耗時報告表。
(a) 同一張票被多個執行緒同時退費（會員與員工混合）：恰一個成功、恰一筆退款列，其餘 TICKET_NOT_REFUNDABLE。
(b) 同一張計次卡同時退費與刷卡入場：不死結；退費成功且入場被拒（NO_VALID_TICKET），或入場成功且退費被拒（在場中，
    TICKET_NOT_REFUNDABLE），不可兩者皆成功。退費鎖 member → member_ticket，入場鎖 member → venue → member_ticket；
    若退費改成 member_ticket → member，會與入場互相等待而死結（重複多回合以提高命中率）。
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
from app.modules.access import service as access
from app.modules.access.payable import MemberTicketSource
from app.modules.payments import service as payments
from app.modules.payments.source import register_source, unregister_source
from app.platform.auth import Principal
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8")]
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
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
    lines = ["", "【R8 票券退費並行測試報告】", f"{'情境':<44}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<44}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


@pytest.fixture
def world(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    pool = create_engine(test_database_url, pool_size=N * 4, max_overflow=N * 4, pool_pre_ping=True)
    register_source("member_ticket", MemberTicketSource())
    with migrated_engine.begin() as c:
        staff = c.execute(text(
            "INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd','h') RETURNING id"
        )).scalar_one()
        gym = c.execute(text(
            "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
            "VALUES ('健身房','健身','entry',50,'06:00','22:00','open',now()) RETURNING id"
        )).scalar_one()
        tt = c.execute(text(
            "INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
            "VALUES ('10次卡',:v,'punch_card',10,90,1000,'active',now()) RETURNING id"
        ), {"v": gym}).scalar_one()
    w = {"engine": migrated_engine, "pool": pool, "staff": staff, "gym": gym, "tt": tt, "n": 0}
    yield w
    pool.dispose()
    unregister_source("member_ticket")
    truncate_business_tables(migrated_engine)


def add_ticket(w) -> tuple[int, str, int]:
    """新增一位會員與他的計次卡（付款 1000、總 10、剩 5）＋一筆等額付款列；回傳 (member_id, member_no, ticket_id)。"""
    w["n"] += 1
    n = w["n"]
    with w["engine"].begin() as c:
        mid, no = c.execute(text(
            "INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,'h') RETURNING id, member_no"
        ), {"n": f"m{n}", "p": f"09{n:08d}", "e": f"m{n}@x.com"}).one()
        tid = c.execute(text(
            "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
            "status,amount_payable,created_at) VALUES (:m,:t,:v,'punch_card',10,5,'2026-11-01','2026-12-31','active',1000,now()) RETURNING id"
        ), {"m": mid, "t": w["tt"], "v": w["gym"]}).scalar_one()
        c.execute(text(
            "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
            "VALUES (:m,'member_ticket',:s,1000,'payment','online_sim',:k,now())"
        ), {"m": mid, "s": tid, "k": f"seed-{tid}"})
    return mid, no, tid


def refund_rows(w, tid: int) -> int:
    with w["engine"].connect() as c:
        return c.execute(text(
            "SELECT count(*) FROM payment WHERE source_type='member_ticket' AND source_id=:i AND type='refund'"
        ), {"i": tid}).scalar_one()


def ticket_row(w, tid: int) -> dict:
    with w["engine"].connect() as c:
        return dict(c.execute(text("SELECT status, remaining_uses FROM member_ticket WHERE id=:i"), {"i": tid}).mappings().one())


def entry_rows(w, tid: int) -> int:
    with w["engine"].connect() as c:
        return c.execute(text("SELECT count(*) FROM entry WHERE member_ticket_id=:i"), {"i": tid}).scalar_one()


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


def test_同一張票同時退費_恰一個成功_恰一筆退款列(world, request):
    w = world
    mid, _no, tid = add_ticket(w)
    clock = FixedClock(NOW)
    member, staff = Principal("member", mid), Principal("staff", w["staff"], "front_desk")
    jobs = [
        (lambda p=(staff if i % 2 else member): payments.request_refund(w["pool"], clock, p, "member_ticket", tid)) for i in range(N)
    ]
    start = time.perf_counter()
    results = run(jobs)
    secs = time.perf_counter() - start
    assert Counter(results) == {"ok": 1, "TICKET_NOT_REFUNDABLE": N - 1}, Counter(results)
    assert ticket_row(w, tid)["status"] == "refunded"
    assert refund_rows(w, tid) == 1
    with w["engine"].connect() as c:
        assert c.execute(text("SELECT amount FROM payment WHERE source_id=:i AND type='refund'"), {"i": tid}).scalar_one() == 450
    record(request, f"{N}執行緒同時退費同一張票", 1, N - 1, secs)


def test_同一張計次卡同時退費與入場_不死結_兩者不可皆成功(world, request):
    w = world
    clock = FixedClock(NOW)
    ok_total = fail_total = 0
    refund_won = entry_won = 0
    start = time.perf_counter()
    for r in range(ROUNDS):
        mid, no, tid = add_ticket(w)
        member, staff = Principal("member", mid), Principal("staff", w["staff"], "front_desk")
        jobs = [
            (lambda p=(staff if k % 2 else member): payments.request_refund(w["pool"], clock, p, "member_ticket", tid))
            for k in range(N // 2)
        ] + [(lambda: access.entry_scan(w["pool"], clock, no, w["gym"])) for _ in range(N // 2)]
        results = run(jobs)
        refund_res, entry_res = results[: N // 2], results[N // 2 :]
        refund_ok, entry_ok = Counter(refund_res)["ok"], Counter(entry_res)["ok"]
        assert refund_ok + entry_ok == 1, (r, Counter(refund_res), Counter(entry_res))  # 恰一邊成功，不可兩者皆成功
        assert set(refund_res) <= {"ok", "TICKET_NOT_REFUNDABLE"}, (r, Counter(refund_res))
        assert set(entry_res) <= {"ok", "NO_VALID_TICKET", "ALREADY_INSIDE"}, (r, Counter(entry_res))
        row = ticket_row(w, tid)
        if refund_ok:
            refund_won += 1
            assert row == {"status": "refunded", "remaining_uses": 5}, (r, row)
            assert refund_rows(w, tid) == 1 and entry_rows(w, tid) == 0
        else:
            entry_won += 1
            assert row == {"status": "active", "remaining_uses": 4}, (r, row)  # 入場扣 1 次，退費被拒（在場中）
            assert refund_rows(w, tid) == 0 and entry_rows(w, tid) == 1
        ok_total += refund_ok + entry_ok
        fail_total += len(jobs) - refund_ok - entry_ok
    record(request, f"退費×{N//2} 與入場×{N//2}（{ROUNDS}回合）", ok_total, fail_total, time.perf_counter() - start)
    print(f"退費勝 {refund_won} 回、入場勝 {entry_won} 回")
