"""Story 4.11（R8）：100 個請求同時搶場地時段，「不重複預約」由資料庫保證。

每個請求最多同時占 2 條連線（get_session 驗證＋open_uow），故把 app.state.engine 換成
總容量 200 的連線池（db 的 max_connections 為 300）。不使用 independent_connections：
那只給裸連線，測不到 POST /reservations 的完整路徑。
"""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.scheduler import run_due_jobs
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8")]
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
PW = "Abc12345"
N = 100
URL = "/api/v1/reservations"
PAY = "/api/v1/payments"
DAY = "2026-11-06"

_report: list[tuple[str, int, int, float]] = []


@pytest.fixture(scope="module", autouse=True)
def _print_report(request):
    yield
    lines = ["", "【R8 並行測試報告】", f"{'情境':<40}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<40}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    # 暫停 pytest 擷取後再輸出，不加 -s 也看得到（fixture teardown 的 print 會被擷取）
    capman = request.config.pluginmanager.getplugin("capturemanager")
    if capman is None:
        print("\n".join(lines))
        return
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


def record(request, name: str, ok: int, fail: int, secs: float) -> None:
    _report.append((name, ok, fail, secs))
    request.node.user_properties.append(("R8_" + name, f"成功={ok} 失敗={fail} 耗時={secs:.2f}s"))


def ts(day: str, hour: int) -> str:
    return f"{day}T{hour:02d}:00:00+08:00"


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    app.state.engine.dispose()
    app.state.engine = create_engine(test_database_url, pool_size=100, max_overflow=100, pool_pre_ping=True)
    h = hash_password(PW)
    with migrated_engine.begin() as c:
        for i in range(N):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                {"n": f"m{i}", "p": f"09{i:08d}", "e": f"m{i}@x.com", "h": h},
            )
    yield app, migrated_engine
    app.state.engine.dispose()
    truncate_business_tables(migrated_engine)


def add_venues(engine, names: list[str]) -> list[int]:
    with engine.begin() as c:
        for n in names:
            c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                           "VALUES (:n,'羽球場','reservation',4,'08:00','22:00','open',now())"), {"n": n})
        c.execute(text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                       "SELECT id,t.tt,t.p,'2026-01-01',now() FROM venue, (VALUES ('weekday',200),('holiday',400)) AS t(tt,p)"))
        return [r[0] for r in c.execute(text("SELECT id FROM venue ORDER BY id"))]


def login(app, email: str) -> TestClient:
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def clients_for(app, emails: list[str]) -> list[TestClient]:
    return [login(app, e) for e in emails]


def blast(jobs: list[tuple[TestClient, dict]]) -> tuple[list[tuple[int, str | None]], float]:
    """同時送出所有預約請求，回傳 (狀態碼, 錯誤碼) 與耗時。"""
    barrier = Barrier(len(jobs))

    def go(job):
        client, body = job
        barrier.wait()
        res = client.post(URL, json=body)
        return res.status_code, (None if res.status_code == 201 else res.json().get("error", {}).get("code"))

    start = time.perf_counter()
    with ThreadPoolExecutor(len(jobs)) as pool:
        out = list(pool.map(go, jobs))
    return out, time.perf_counter() - start


def assert_no_5xx(results) -> None:
    assert all(s < 500 for s, _ in results), Counter(results)


def count(engine, sql: str) -> int:
    with engine.connect() as c:
        return c.execute(text(sql)).scalar_one()


def emails(lo: int, hi: int) -> list[str]:
    return [f"m{i}@x.com" for i in range(lo, hi)]


@pytest.mark.rule("R1")
def test_100人搶同一時段_恰一人成功(env, request):
    app, engine = env
    (venue,) = add_venues(engine, ["羽球場A"])
    clients = clients_for(app, emails(0, N))
    body = {"venue_id": venue, "start_at": ts(DAY, 19), "hours": 1}
    results, secs = blast([(c, body) for c in clients])
    assert_no_5xx(results)
    cnt = Counter(results)
    assert cnt == {(201, None): 1, (409, "RESERVATION_OVERLAP"): N - 1}, cnt
    assert count(engine, "SELECT count(*) FROM reservation WHERE status IN ('pending_payment','confirmed')") == 1
    assert count(engine, "SELECT count(*) FROM payment") == 0
    record(request, "100人搶同一時段", 1, N - 1, secs)


@pytest.mark.rule("R1")
def test_部分重疊_恰一人成功(env, request):
    app, engine = env
    (venue,) = add_venues(engine, ["羽球場A"])
    clients = clients_for(app, emails(0, N))
    jobs = [(c, {"venue_id": venue, "start_at": ts(DAY, 19 if i < 50 else 20), "hours": 2}) for i, c in enumerate(clients)]
    results, secs = blast(jobs)
    assert_no_5xx(results)
    cnt = Counter(results)
    assert cnt == {(201, None): 1, (409, "RESERVATION_OVERLAP"): N - 1}, cnt
    assert count(engine, "SELECT count(*) FROM reservation") == 1
    record(request, "50人19-21 vs 50人20-22", 1, N - 1, secs)


@pytest.mark.rule("R1")
def test_相鄰時段_每時段恰一人成功(env, request):
    app, engine = env
    (venue,) = add_venues(engine, ["羽球場A"])
    clients = clients_for(app, emails(0, N))
    jobs = [(c, {"venue_id": venue, "start_at": ts(DAY, 19 + min(i // 33, 2)), "hours": 1}) for i, c in enumerate(clients)]
    results, secs = blast(jobs)
    assert_no_5xx(results)
    cnt = Counter(results)
    assert cnt == {(201, None): 3, (409, "RESERVATION_OVERLAP"): N - 3}, cnt
    with engine.connect() as c:
        starts = sorted(r[0] for r in c.execute(text("SELECT extract(hour FROM start_at AT TIME ZONE 'Asia/Taipei') FROM reservation")))
    assert starts == [19, 20, 21], starts
    record(request, "相鄰時段 19/20/21", 3, N - 3, secs)


def test_重複20回_每回恰一人成功(env, request):
    app, engine = env
    (venue,) = add_venues(engine, ["羽球場A"])
    clients = clients_for(app, emails(0, N))
    body = {"venue_id": venue, "start_at": ts(DAY, 19), "hours": 1}
    total = 0.0
    for rnd in range(20):
        results, secs = blast([(c, body) for c in clients])
        total += secs
        assert_no_5xx(results)
        cnt = Counter(results)
        assert cnt == {(201, None): 1, (409, "RESERVATION_OVERLAP"): N - 1}, (rnd, cnt)
        assert count(engine, "SELECT count(*) FROM payment") == 0
        with engine.begin() as c:
            c.execute(text("DELETE FROM reservation"))
    record(request, "情境1 重複20回", 20, 20 * (N - 1), total)


@pytest.mark.rule("R16")
def test_付款_逾時job_他人預約_三方競爭_狀態自洽(env, request):
    app, engine = env
    (venue,) = add_venues(engine, ["羽球場A"])
    owner = login(app, "m0@x.com")
    others = clients_for(app, emails(1, 4))
    rounds = 8
    start = time.perf_counter()
    outcomes = Counter()
    for i in range(rounds):
        day = f"2026-11-{10 + i:02d}"
        with engine.begin() as c:
            rid = c.execute(
                text("INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
                     "SELECT m.id,:v,:d,:s,:e,'pending_payment',200,:dl,now() FROM member m WHERE m.email='m0@x.com' RETURNING id"),
                {"v": venue, "d": day, "s": ts(day, 14), "e": ts(day, 15), "dl": ts(day, 10)},
            ).scalar_one()
        barrier = Barrier(1 + 1 + len(others))

        def pay():
            barrier.wait()
            return owner.post(PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": f"k{i}"})

        def job():
            barrier.wait()
            # job 的「現在」晚於期限；付款與預約用 app 時鐘（期限前），故付款與他人預約仍可能搶到
            return run_due_jobs(datetime(2026, 11, 10 + i, 11, 0, tzinfo=TZ), engine)

        def book(c):
            barrier.wait()
            return c.post(URL, json={"venue_id": venue, "start_at": ts(day, 14), "hours": 1})

        with ThreadPoolExecutor(2 + len(others)) as pool:
            fp, fj = pool.submit(pay), pool.submit(job)
            fbs = [pool.submit(book, c) for c in others]
            res, _ = fp.result(), fj.result()
            books = [f.result() for f in fbs]
        assert all(r.status_code < 500 for r in [res, *books]), [r.text for r in [res, *books]]
        with engine.connect() as c:
            status = c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()
            pays = c.execute(text("SELECT count(*) FROM payment WHERE source_id=:i"), {"i": rid}).scalar_one()
            active = c.execute(
                text("SELECT count(*) FROM reservation WHERE venue_id=:v AND use_date=:d AND status IN ('pending_payment','confirmed')"),
                {"v": venue, "d": day},
            ).scalar_one()
        assert (status, pays) in {("confirmed", 1), ("cancelled", 0)}, (status, pays)
        assert active <= 1, active
        # 有 payment 若且唯若預約為 confirmed（逐筆檢查所有帳）
        with engine.connect() as c:
            orphan = c.execute(text(
                "SELECT count(*) FROM payment p LEFT JOIN reservation r ON r.id=p.source_id WHERE r.status IS DISTINCT FROM 'confirmed' AND r.status IS DISTINCT FROM 'no_show'"  # 前幾輪已確認、後來過了點交時間者會被未到場 job 改為 no_show（Story 7.1），仍是有帳的已付款狀態
            )).scalar_one()
        assert orphan == 0
        if status == "confirmed":
            assert res.status_code == 200 and all(b.status_code == 409 for b in books)
        else:
            assert res.status_code == 422
            # job 先取消釋出時段後，他人預約可能成功（201），否則為時段重疊（409）
            assert all(b.status_code in (201, 409) for b in books), [b.status_code for b in books]
        outcomes[status] += 1
    record(request, "付款/逾時job/他人預約 三方", outcomes["confirmed"], outcomes["cancelled"], time.perf_counter() - start)


@pytest.mark.rule("R10")
def test_R10_同會員100個不同場地_恰2個成功(env, request):
    app, engine = env
    venues = add_venues(engine, [f"羽球場{i:03d}" for i in range(N)])
    clients = [login(app, "m0@x.com") for _ in range(N)]
    jobs = [(c, {"venue_id": v, "start_at": ts(DAY, 10), "hours": 1}) for c, v in zip(clients, venues)]
    results, secs = blast(jobs)
    assert_no_5xx(results)
    cnt = Counter(results)
    assert cnt == {(201, None): 2, (422, "DAILY_CAP_EXCEEDED"): N - 2}, cnt
    assert count(engine, "SELECT count(*) FROM reservation") == 2
    record(request, "R10 同會員100請求", 2, N - 2, secs)
