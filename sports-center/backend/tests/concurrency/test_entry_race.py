"""Story 5.11（R8、R4、R14）：入場人數與扣次的並行正確性，由資料庫鎖保證。

涵蓋 epics 5.11 七條 AC，並一併補 deferred-work 的並行缺口：
5.7 離場（同會員並行離場、離場加扣與再入場）、5.8 閉館（手動離場 vs 閉館 job 的鎖順序）、
5.4 售票（同 Idempotency-Key 並行）。

做法比照 test_reservation_race.py：Barrier 同步起跑、每個執行緒各自一個 TestClient、
app.state.engine 換成加大的連線池（db 的 max_connections 為 300）、只斷言不變量。
每個請求最多占 2 條連線，200 個請求的情境以 Semaphore 把「同時在途」限制在 100，避免連線池被
第一條連線占滿而互等。
"""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from threading import Barrier, Semaphore
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from app.modules.access.jobs import AUTO_EXIT_JOB
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.scheduler import JobRegistry, run_due_jobs
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8"), pytest.mark.rule("R4")]
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
CLOSING = datetime(2026, 11, 5, 22, 0, tzinfo=TZ)
PW = "Abc12345"
N = 100
GYM, POOL = "健身房", "泳池"
CAPACITY = {GYM: 60, POOL: 40}

_report: list[tuple[str, int, int, float]] = []


def record(request, name: str, ok: int, fail: int, secs: float) -> None:
    _report.append((name, ok, fail, secs))
    request.node.user_properties.append(("R8_" + name, f"成功={ok} 失敗={fail} 耗時={secs:.2f}s"))


@pytest.fixture(scope="module", autouse=True)
def _print_report(request):
    """全部情境結束後印出報告表；暫停 pytest 擷取，不加 -s 也看得到。"""
    yield
    capman = request.config.pluginmanager.getplugin("capturemanager")
    if capman is None or not _report:
        return
    lines = ["", "【R8／R4 入場並行測試報告】", f"{'情境':<44}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}"]
    lines += [f"{name:<44}{ok:>6}{fail:>6}{secs:>10.2f}" for name, ok, fail, secs in _report]
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


class World:
    """測試用資料：N 位持票會員（racers）、各場地的在場「填充」會員（fillers）。"""

    def __init__(self, app, engine):
        self.app, self.engine = app, engine
        self.venue: dict[str, int] = {}
        self.racers: list[dict] = []  # {id, no, tickets: {venue_name: ticket_id}}
        self.fillers: dict[str, list[dict]] = {GYM: [], POOL: []}  # {id, no, ticket_id}
        self.ticket_type = 0

    def login_staff(self, n: int) -> list[TestClient]:
        """登入一次，把 cookie 複製給 n 個 client（避免登入限速、省 argon2 時間）。"""
        base = TestClient(self.app)
        res = base.post("/api/v1/auth/staff/login", json={"username": "front_desk", "password": PW})
        assert res.status_code == 200, res.text
        clients = []
        for _ in range(n):
            c = TestClient(self.app)
            c.cookies.update(base.cookies)
            clients.append(c)
        return clients

    def set_clock(self, at: datetime) -> None:
        self.app.state.clock = FixedClock(at)

    def add_members(self, prefix: str, count: int, offset: int) -> list[dict]:
        h = hash_password(PW)
        with self.engine.begin() as c:
            for i in range(count):
                k = offset + i
                c.execute(
                    text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                    {"n": f"{prefix}{k}", "p": f"09{k:08d}", "e": f"{prefix}{k}@x.com", "h": h},
                )
            return [
                {"id": r[0], "no": r[1]}
                for r in c.execute(text("SELECT id, member_no FROM member WHERE email LIKE :p ORDER BY id"), {"p": f"{prefix}%@x.com"})
            ]

    def add_ticket(self, member_id: int, venue: str, *, kind="punch_card", remaining: int | None = 5) -> int:
        total = None if kind == "monthly" else 10
        with self.engine.begin() as c:
            return c.execute(
                text(
                    "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
                    "status,amount_payable,created_at) VALUES (:m,:t,:v,:k,:tot,:r,:s,:e,'active',100,:now) RETURNING id"
                ),
                {"m": member_id, "t": self.ticket_type, "v": self.venue[venue], "k": kind, "tot": total,
                 "r": remaining, "s": date(2026, 10, 1), "e": date(2026, 12, 31), "now": NOW},
            ).scalar_one()

    def add_entry(self, member_id: int, ticket_id: int, venue: str, at: datetime) -> None:
        with self.engine.begin() as c:
            c.execute(
                text("INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at) VALUES (:m,:t,:v,:at)"),
                {"m": member_id, "t": ticket_id, "v": self.venue[venue], "at": at},
            )

    def make_racers(self, n: int = N, venues=(GYM,), remaining: int = 5) -> None:
        self.racers = self.add_members("r", n, 0)
        for m in self.racers:
            m["tickets"] = {v: self.add_ticket(m["id"], v, remaining=remaining) for v in venues}

    def make_fillers(self, venue: str, n: int) -> None:
        """n 位已在場的填充會員（月票，不涉及扣次）。"""
        offset = 1000 if venue == GYM else 2000
        self.fillers[venue] = self.add_members("f" if venue == GYM else "p", n, offset)
        for m in self.fillers[venue]:
            m["ticket_id"] = self.add_ticket(m["id"], venue, kind="monthly", remaining=None)
            self.add_entry(m["id"], m["ticket_id"], venue, NOW)

    def reset_round(self, remaining: int = 5) -> None:
        """清掉入場紀錄、恢復 racers 的剩餘次數，並讓填充會員重新在場。"""
        with self.engine.begin() as c:
            c.execute(text("DELETE FROM entry"))
            c.execute(
                text("UPDATE member_ticket SET remaining_uses=:r WHERE kind='punch_card'"), {"r": remaining}
            )
        for venue, ms in self.fillers.items():
            for m in ms:
                self.add_entry(m["id"], m["ticket_id"], venue, NOW)

    def scalar(self, sql: str, **params):
        with self.engine.connect() as c:
            return c.execute(text(sql), params).scalar_one()

    def occupancy(self, venue: str) -> int:
        return self.scalar("SELECT count(*) FROM entry WHERE venue_id=:v AND exit_at IS NULL", v=self.venue[venue])


@pytest.fixture
def world(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)
    app.state.engine.dispose()
    app.state.engine = create_engine(test_database_url, pool_size=100, max_overflow=100, pool_pre_ping=True)
    w = World(app, migrated_engine)
    with migrated_engine.begin() as c:
        c.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('fd','front_desk','0900000000','front_desk',:h)"),
            {"h": hash_password(PW)},
        )
        for name, cap in CAPACITY.items():
            c.execute(
                text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                     "VALUES (:n,:n,'entry',:c,'08:00','22:00','open',now())"),
                {"n": name, "c": cap},
            )
        w.venue = {r[0]: r[1] for r in c.execute(text("SELECT name, id FROM venue"))}
        w.ticket_type = c.execute(
            text("INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
                 "VALUES ('10次卡',:v,'punch_card',10,90,1000,'active',now()) RETURNING id"),
            {"v": w.venue[GYM]},
        ).scalar_one()
    yield w
    w.app.state.engine.dispose()
    truncate_business_tables(migrated_engine)


Job = tuple[TestClient, str, str, dict, dict | None]  # (client, method, url, json, headers)


def blast(jobs: list[Job], max_inflight: int | None = None) -> tuple[list[tuple[int, str | None, dict]], float]:
    """Barrier 同步起跑，回傳每個請求的 (狀態碼, 錯誤碼, 回應 JSON) 與耗時；順序與 jobs 相同。"""
    barrier = Barrier(len(jobs))
    gate = Semaphore(max_inflight or len(jobs))

    def go(job: Job):
        client, method, url, body, headers = job
        barrier.wait()
        with gate:
            res = client.request(method, url, json=body, headers=headers)
        data = res.json()
        code = data.get("error", {}).get("code") if res.status_code >= 400 else None
        return res.status_code, code, data

    start = time.perf_counter()
    with ThreadPoolExecutor(len(jobs)) as pool:
        out = list(pool.map(go, jobs))
    return out, time.perf_counter() - start


def entry_job(c: TestClient, venue_id: int, no: str) -> Job:
    return c, "POST", f"/api/v1/venues/{venue_id}/entry-scan", {"member_no": no}, None


def exit_job(c: TestClient, venue_id: int, no: str) -> Job:
    return c, "POST", f"/api/v1/venues/{venue_id}/exit-scan", {"member_no": no}, None


def no_5xx(results) -> None:
    """無 5xx；死結或鎖逾時都會變成 5xx。"""
    assert all(s < 500 for s, _, _ in results), Counter((s, c) for s, c, _ in results)


def tally(results) -> Counter:
    return Counter((s, c) for s, c, _ in results)


def remaining_counter(w: World, venue: str = GYM) -> Counter:
    with w.engine.connect() as c:
        return Counter(r[0] for r in c.execute(text(
            "SELECT remaining_uses FROM member_ticket WHERE kind='punch_card' AND venue_id=:v"), {"v": w.venue[venue]}))


# ---- AC1：容量只差 1 人，100 人同時刷卡 ----


def race_last_seat(w: World, clients) -> tuple[Counter, float]:
    gym = w.venue[GYM]
    results, secs = blast([entry_job(c, gym, m["no"]) for c, m in zip(clients, w.racers)])
    no_5xx(results)
    cnt = tally(results)
    assert cnt == {(201, None): 1, (409, "VENUE_FULL"): N - 1}, cnt
    assert w.occupancy(GYM) == CAPACITY[GYM]  # 絕不超過容量
    # 成功者剩 4 次、失敗者的卡仍為 5（失敗者不扣次）
    assert remaining_counter(w) == Counter({4: 1, 5: N - 1}), remaining_counter(w)
    return cnt, secs


def test_容量差1人_100人同時入場_恰1人成功(world, request):
    world.make_racers()
    world.make_fillers(GYM, 59)
    cnt, secs = race_last_seat(world, world.login_staff(N))
    record(request, "情境1 容量差1人 100人搶", 1, N - 1, secs)


def test_情境1重複20回_每回成功數皆為1(world, request):
    world.make_racers()
    world.make_fillers(GYM, 59)
    clients = world.login_staff(N)
    total = 0.0
    for _ in range(20):
        _, secs = race_last_seat(world, clients)  # 每回內部已斷言成功數恰為 1
        total += secs
        world.reset_round()
    record(request, "情境1 重複20回", 20, 20 * (N - 1), total)


# ---- AC2：同一會員同時刷 ----


def test_同一會員剩1次_100次同時入場_恰1次成功(world, request):
    world.make_racers(n=1, remaining=1)
    m = world.racers[0]
    results, secs = blast([entry_job(c, world.venue[GYM], m["no"]) for c in world.login_staff(N)])
    no_5xx(results)
    assert tally(results) == {(201, None): 1, (409, "ALREADY_INSIDE"): N - 1}, tally(results)
    assert world.scalar("SELECT remaining_uses FROM member_ticket") == 0  # 不出現負數
    assert world.occupancy(GYM) == 1
    record(request, "情境2 同會員100次入場", 1, N - 1, secs)


# ---- AC3：50 人入場與 1 人離場同時 ----


def test_容量60在場59_50人入場加1人離場_任何時刻不超額(world, request):
    world.make_racers(n=50)
    world.make_fillers(GYM, 59)
    clients = world.login_staff(51)
    gym = world.venue[GYM]
    start = time.perf_counter()
    ok_total = fail_total = 0
    for _ in range(5):
        jobs = [entry_job(c, gym, m["no"]) for c, m in zip(clients, world.racers)]
        jobs.append(exit_job(clients[50], gym, world.fillers[GYM][0]["no"]))
        results, _ = blast(jobs)
        no_5xx(results)
        entries, leave = results[:50], results[50]
        assert leave[:2] == (200, None), leave[:2]
        won = [d for s, _, d in entries if s == 201]
        assert 1 <= len(won) <= 2, tally(entries)  # 離場先釋出名額時最多 2 人，否則 1 人
        assert all(s == 201 or (s, c) == (409, "VENUE_FULL") for s, c, _ in entries), tally(entries)
        # 「任何時刻 ≤ 容量」的驗證方式：入場人數是在鎖住 venue 列的交易內、插入後現算，
        # 每個 201 回應的 occupancy 就是該時刻的在場人數，故逐一斷言 ≤ 容量；結束後再查一次實際在場人數。
        assert all(d["occupancy"] <= CAPACITY[GYM] for d in won), [d["occupancy"] for d in won]
        assert world.occupancy(GYM) == CAPACITY[GYM] - 1 - 1 + len(won) <= CAPACITY[GYM]
        ok_total += len(won) + 1
        fail_total += 50 - len(won)
        world.reset_round()
    record(request, "情境3 50入場+1離場 x5回", ok_total, fail_total, time.perf_counter() - start)


# ---- AC4：兩場地各自判斷容量（R14） ----


@pytest.mark.rule("R14")
def test_健身房與泳池各差1人_各100人同時搶_各恰1人成功(world, request):
    world.make_racers(venues=(GYM, POOL))
    world.make_fillers(GYM, 59)
    world.make_fillers(POOL, 39)
    clients = world.login_staff(2 * N)
    # 兩場地的請求交錯排列：Semaphore 放行時兩個場地同時在途，才驗得出彼此不阻塞
    jobs = []
    for i, m in enumerate(world.racers):
        jobs.append(entry_job(clients[i], world.venue[GYM], m["no"]))
        jobs.append(entry_job(clients[N + i], world.venue[POOL], m["no"]))
    results, secs = blast(jobs, max_inflight=100)
    no_5xx(results)
    for part in (results[0::2], results[1::2]):  # 偶數位為健身房、奇數位為泳池
        assert tally(part) == {(201, None): 1, (409, "VENUE_FULL"): N - 1}, tally(part)
    assert (world.occupancy(GYM), world.occupancy(POOL)) == (CAPACITY[GYM], CAPACITY[POOL])
    for venue in (GYM, POOL):  # 成功者剩 4 次、失敗者不扣次
        assert remaining_counter(world, venue) == Counter({4: 1, 5: N - 1}), (venue, remaining_counter(world, venue))
    record(request, "情境4 兩場地各100人搶", 2, 2 * (N - 1), secs)


# ---- 5.7：離場 ----


def test_同一會員同時刷離場_只成功1次_只加扣1次(world, request):
    world.make_racers(n=1, remaining=5)  # 5 = 入場時已扣 1 之後
    m = world.racers[0]
    world.add_entry(m["id"], m["tickets"][GYM], GYM, datetime(2026, 11, 5, 8, 0, tzinfo=TZ))  # 在場 2 小時 → 加扣 1
    results, secs = blast([exit_job(c, world.venue[GYM], m["no"]) for c in world.login_staff(N)])
    no_5xx(results)
    assert tally(results) == {(200, None): 1, (404, "NO_ENTRY_RECORD"): N - 1}, tally(results)
    assert world.scalar("SELECT remaining_uses FROM member_ticket") == 4  # 5 → 4，不可重複加扣
    assert world.occupancy(GYM) == 0
    record(request, "5.7 同會員100次離場", 1, N - 1, secs)


def test_離場加扣與再入場同時_扣次不互相覆寫(world, request):
    world.make_racers(n=1, remaining=5)
    m = world.racers[0]
    gym = world.venue[GYM]
    clients = world.login_staff(2)
    start = time.perf_counter()
    reentered = 0
    for _ in range(20):
        with world.engine.begin() as c:
            c.execute(text("DELETE FROM entry"))
            c.execute(text("UPDATE member_ticket SET remaining_uses=5"))
        world.add_entry(m["id"], m["tickets"][GYM], GYM, datetime(2026, 11, 5, 8, 0, tzinfo=TZ))
        results, _ = blast([exit_job(clients[0], gym, m["no"]), entry_job(clients[1], gym, m["no"])])
        no_5xx(results)
        leave, enter = results
        assert leave[:2] == (200, None), leave[:2]
        left = world.scalar("SELECT remaining_uses FROM member_ticket")
        if enter[0] == 201:  # 離場先完成：加扣 1（5→4）再入場扣 1（→3）
            assert (left, world.occupancy(GYM)) == (3, 1), (left, world.occupancy(GYM))
            reentered += 1
        else:  # 入場先到：ALREADY_INSIDE，只有離場加扣（5→4）
            assert enter[:2] == (409, "ALREADY_INSIDE"), enter[:2]
            assert (left, world.occupancy(GYM)) == (4, 0), (left, world.occupancy(GYM))
    record(request, "5.7 離場與再入場 x20回", reentered, 20 - reentered, time.perf_counter() - start)


# ---- 5.8：手動離場 vs 閉館 job ----


def test_手動離場與閉館job同時處理同一批會員_不死結_只離場一次只扣一次(world, request):
    count = 30
    world.make_racers(n=count, remaining=5)
    gym = world.venue[GYM]
    # FixedClock 設在剛好閉館時間 22:00：手動離場的 exit_at 是 now（5.7），job 的是入場日閉館時間，兩者相同
    world.set_clock(CLOSING)
    clients = world.login_staff(count)
    registry = JobRegistry()
    registry.register(AUTO_EXIT_JOB)
    start = time.perf_counter()
    manual_ok = 0
    for _ in range(5):
        with world.engine.begin() as c:
            c.execute(text("DELETE FROM entry"))
            c.execute(text("UPDATE member_ticket SET remaining_uses=5"))
        for m in world.racers:
            world.add_entry(m["id"], m["tickets"][GYM], GYM, datetime(2026, 11, 5, 19, 0, tzinfo=TZ))
        barrier = Barrier(count + 1)

        def manual(c, m):
            barrier.wait()
            res = c.post(f"/api/v1/venues/{gym}/exit-scan", json={"member_no": m["no"]})
            return res.status_code, (res.json().get("error", {}).get("code") if res.status_code >= 400 else None)

        def sweep():
            barrier.wait()
            return run_due_jobs(CLOSING, world.engine, registry)

        with ThreadPoolExecutor(count + 1) as pool:
            fj = pool.submit(sweep)
            fms = [pool.submit(manual, c, m) for c, m in zip(clients, world.racers)]
            tick = fj.result()
            manual_results = [f.result() for f in fms]
        assert not tick.skipped and all(j.failed == 0 for j in tick.jobs), tick  # job 無例外（含死結）
        assert all(s < 500 for s, _ in manual_results), Counter(manual_results)
        # 手動輸家（job 先處理）為 404；贏家為 200；不得有其他結果
        assert all(r in {(200, None), (404, "NO_ENTRY_RECORD")} for r in manual_results), Counter(manual_results)
        manual_ok += sum(1 for r in manual_results if r[0] == 200)
        with world.engine.connect() as c:
            exits = [r[0] for r in c.execute(text("SELECT exit_at FROM entry"))]
            left = Counter(r[0] for r in c.execute(text("SELECT remaining_uses FROM member_ticket")))
        # 每人只離場一次：每位會員恰一筆 entry 且已離場；exit_at 兩條路徑皆為 22:00（接受 exit_at=閉館時間或 now，兩者此處相同）
        assert len(exits) == count and all(e == CLOSING for e in exits), exits
        assert left == {3: count}, left  # 19:00→22:00 計 3 小時，加扣 2（5→3），只扣一次
    record(request, "5.8 手動離場vs閉館job x5回", manual_ok, 5 * count - manual_ok, time.perf_counter() - start)


# ---- 5.4：櫃台同鍵並行售票 ----


def test_櫃台同一Idempotency_Key同時送出_只建1張票1筆付款(world, request):
    world.make_racers(n=1, venues=())
    m = world.racers[0]
    body = {"member_no": m["no"], "ticket_type_id": world.ticket_type}
    jobs = [(c, "POST", "/api/v1/counter/tickets", body, {"Idempotency-Key": "same-key-0001"}) for c in world.login_staff(50)]
    results, secs = blast(jobs)
    no_5xx(results)
    assert tally(results) == {(200, None): 50}, tally(results)  # 其餘請求回放同一筆
    assert len({d["payment_id"] for _, _, d in results}) == 1
    assert world.scalar("SELECT count(*) FROM member_ticket") == 1
    assert world.scalar("SELECT count(*) FROM payment") == 1
    record(request, "5.4 同鍵50次售票", 1, 49, secs)
