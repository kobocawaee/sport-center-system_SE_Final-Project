"""Story 8.10（R8）：課程名額並行正確性，證明 NFR-1 對課程報名成立。

仿 Story 4.11：100 位會員各自登入、走完整 HTTP 路徑，連線池 200，Barrier 同時放行；
每個情境結束都檢查全域不變量（`check_invariants`）。結束時輸出各情境成功數、失敗數與耗時。
純測試：不改任何正式碼；若測試揭露 bug，停下來回報。
"""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.modules.courses import repository as courses_repo
from app.modules.courses import service as courses_service
from app.modules.identity.notification_service import NotificationService
from app.platform.auth import Principal, hash_password
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.notify import register_notifier
from tests.integration.test_courses import PW, add_session, client, env, make  # noqa: F401  env 為 fixture
from tests.integration.test_enrollment import NOW, START, rows, setup
from tests.integration.test_promote_waitlist import fill, waiters

pytestmark = [pytest.mark.concurrency, pytest.mark.rule("R8")]
N = 100
ROUNDS = 5
T1 = "'2026-11-09 10:00+08'::timestamptz"  # PATCH 情境專用時段（setup 預設場次在 11-08，避開同教室衝突）
PAY = "/api/v1/payments"
SESSIONS = "/api/v1/sessions"
ENROLL = "/api/v1/enrollments"
OCCUPIED = "('enrolled','pending_payment','attended','absent')"
ACTIVE = "('enrolled','waitlisted','pending_payment','attended','absent')"

_payment_floor = [0]  # 付款帳 append-only，多回合情境清報名後舊付款列變孤兒；不變量只看此 id 之後的付款
_report: list[tuple[str, int, int, float, str]] = []


@pytest.fixture(scope="module", autouse=True)
def _print_report(request):
    yield
    lines = [
        "", "【R8 課程並行測試報告】",
        "欄位定義：成功＝結果符合預期的請求數（多回合情境為回合數），失敗＝不符合預期的數量；預期內的 SESSION_FULL、COURSE_INACTIVE 等算成功，結果分布見備註。",
        f"{'情境':<44}{'成功':>6}{'失敗':>6}{'耗時(s)':>10}  備註",
    ]
    lines += [f"{name:<44}{ok:>6}{fail:>6}{secs:>10.2f}  {note}" for name, ok, fail, secs, note in _report]
    capman = request.config.pluginmanager.getplugin("capturemanager")
    if capman is None:
        print("\n".join(lines))
        return
    with capman.global_and_fixture_disabled():
        print("\n".join(lines))


def record(request, name: str, ok: int, fail: int, secs: float, note: str = "") -> None:
    _report.append((name, ok, fail, secs, note))
    request.node.user_properties.append(("R8_" + name, f"成功={ok} 失敗={fail} 耗時={secs:.2f}s {note}".rstrip()))


@pytest.fixture
def cenv(env, test_database_url):  # noqa: F811
    """課程環境 + 100 位會員 m0..m99@x.com + 連線池 200（每個請求最多同時占 2 條連線）。"""
    app, engine, ids = env
    register_notifier(NotificationService())
    app.state.engine.dispose()
    app.state.engine = create_engine(test_database_url, pool_size=100, max_overflow=100, pool_pre_ping=True)
    h = hash_password(PW)
    with engine.begin() as c:
        for i in range(N):
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                {"n": f"m{i}", "p": f"09{i:08d}", "e": f"m{i}@x.com", "h": h},
            )
    _payment_floor[0] = 0
    yield app, engine, ids
    app.state.engine.dispose()


def login(app, email: str) -> TestClient:
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
    return c


def logins(app, emails: list[str]) -> list[TestClient]:
    return [login(app, e) for e in emails]


def members(lo: int, hi: int) -> list[str]:
    return [f"m{i}@x.com" for i in range(lo, hi)]


def code_of(res) -> tuple[int, str | None]:
    return res.status_code, (None if res.status_code < 400 else res.json().get("error", {}).get("code"))


def blast(fns) -> tuple[list, float]:
    """同時放行所有 callable，依序回傳各自結果（例外也原樣回傳，之後由斷言判讀）與耗時。"""
    barrier = Barrier(len(fns))

    def go(fn):
        barrier.wait()
        try:
            return fn()
        except BaseException as exc:  # noqa: BLE001
            return exc

    start = time.perf_counter()
    with ThreadPoolExecutor(len(fns)) as pool:
        out = list(pool.map(go, fns))
    return out, time.perf_counter() - start


def no_errors(results) -> None:
    """沒有 5xx、沒有未預期例外（含死結）。"""
    for r in results:
        assert not isinstance(r, BaseException) or isinstance(r, DomainError), repr(r)
        if hasattr(r, "status_code"):
            assert r.status_code < 500, r.text


def pay(c, sid, key):
    return lambda: c.post(PAY, json={"source_type": "enrollment", "target": sid, "outcome": "success"}, headers={"Idempotency-Key": key})


def num(engine, sql, **p) -> int:
    return rows(engine, sql, **p)[0]["n"]


def check_invariants(engine) -> None:
    """AC5：占用數不超過名額、無重複有效報名、付款與報名一致（payment 每來源至多一筆、退款至多一筆）。"""
    over = rows(engine, f"""SELECT s.id FROM course_session s JOIN course c ON c.id=s.course_id
        WHERE (SELECT count(*) FROM enrollment e WHERE e.session_id=s.id AND e.status IN {OCCUPIED}) > c.seat_limit""")
    assert over == [], f"超額場次 {over}"
    dup = rows(engine, f"SELECT member_id, session_id FROM enrollment WHERE status IN {ACTIVE} GROUP BY 1,2 HAVING count(*)>1")
    assert dup == [], f"重複有效報名 {dup}"
    pays = rows(engine, "SELECT source_id FROM payment WHERE source_type='enrollment' AND type='payment' GROUP BY 1 HAVING count(*)>1")
    assert pays == [], f"重複付款 {pays}"
    refunds = rows(engine, "SELECT source_id FROM payment WHERE source_type='enrollment' AND type='refund' GROUP BY 1 HAVING count(*)>1")
    assert refunds == [], f"重複退款 {refunds}"
    unpaid = rows(engine, """SELECT e.id FROM enrollment e WHERE e.status IN ('enrolled','attended','absent') AND NOT EXISTS
        (SELECT 1 FROM payment p WHERE p.source_type='enrollment' AND p.source_id=e.id AND p.type='payment')""")
    assert unpaid == [], f"已報名但無付款 {unpaid}"
    # 付款與報名一一對應：每筆付款都要有同會員的報名，且為 enrolled／attended／absent；
    # cancelled 者只在有退款時才可有付款列；waitlisted／pending_payment 不得有付款列（失敗請求不留付款列）。
    orphan = rows(engine, """SELECT p.id FROM payment p LEFT JOIN enrollment e ON e.id=p.source_id
        WHERE p.id > :floor AND p.source_type='enrollment' AND p.type='payment' AND (e.id IS NULL OR e.member_id<>p.member_id OR
        (e.status NOT IN ('enrolled','attended','absent') AND NOT (e.status='cancelled' AND EXISTS
        (SELECT 1 FROM payment r WHERE r.source_type='enrollment' AND r.source_id=e.id AND r.type='refund'))))""", floor=_payment_floor[0])
    assert orphan == [], f"孤兒或不一致的付款列 {orphan}"
    orphan_refund = rows(engine, """SELECT r.id FROM payment r WHERE r.id > :floor AND r.source_type='enrollment' AND r.type='refund' AND NOT EXISTS
        (SELECT 1 FROM payment p WHERE p.source_type='enrollment' AND p.source_id=r.source_id AND p.type='payment')""", floor=_payment_floor[0])
    assert orphan_refund == [], f"無對應付款的退款 {orphan_refund}"


def waitlist_positions(engine, sid) -> list[int]:
    """場次所有 `waitlisted` 報名的候補順位（走正式的 `repo.waitlist_position`），依順位排序。"""
    ids = [r["id"] for r in rows(engine, "SELECT id FROM enrollment WHERE session_id=:s AND status='waitlisted'", s=sid)]
    with Session(engine) as db:
        return sorted(courses_repo.waitlist_position(db, i) for i in ids)


def status_of(engine, eid) -> str:
    return rows(engine, "SELECT status FROM enrollment WHERE id=:i", i=eid)[0]["status"]


def reset_session(engine) -> None:
    with engine.begin() as c:
        _payment_floor[0] = c.execute(text("SELECT coalesce(max(id),0) FROM payment")).scalar_one()
        for t in ("notification", "violation", "suspension"):
            c.execute(text(f"DELETE FROM {t}"))
        c.execute(text("DELETE FROM enrollment"))
        c.execute(text("UPDATE course_session SET status='open'"))
        c.execute(text("UPDATE course SET status='active'"))


def test_AC1_名額2已1人_100人同時報名_恰1人成功(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    fill(engine, sid, 1)
    clients = logins(app, members(0, N))
    results, secs = blast([pay(c, sid, f"k{i}") for i, c in enumerate(clients)])
    no_errors(results)
    cnt = Counter(code_of(r) for r in results)
    assert cnt == {(200, None): 1, (409, "SESSION_FULL"): N - 1}, cnt
    assert num(engine, f"SELECT count(*) AS n FROM enrollment WHERE session_id=:s AND status='enrolled'", s=sid) == 2
    assert num(engine, "SELECT count(*) AS n FROM enrollment") == 2  # 失敗者無任何報名列
    assert num(engine, "SELECT count(*) AS n FROM payment WHERE type='payment'") == 2  # 種入 1 筆＋成功者 1 筆
    check_invariants(engine)
    record(request, "AC1 名額2已1人 100人搶", N, 0, secs, f"搶到 1／SESSION_FULL {N - 1}")


def test_AC2_名額1_100人同時報名_恰1人成功(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=1)
    clients = logins(app, members(0, N))
    results, secs = blast([pay(c, sid, f"k{i}") for i, c in enumerate(clients)])
    no_errors(results)
    cnt = Counter(code_of(r) for r in results)
    assert cnt == {(200, None): 1, (409, "SESSION_FULL"): N - 1}, cnt
    assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='enrolled'") == 1
    assert num(engine, "SELECT count(*) AS n FROM payment") == 1
    check_invariants(engine)
    record(request, "AC2 名額1 100人搶", N, 0, secs, f"搶到 1／SESSION_FULL {N - 1}")


def test_AC2_重複5回_每回恰1人成功(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=1)
    clients = logins(app, members(0, N))
    total, ok = 0.0, 0
    for rnd in range(ROUNDS):
        reset_session(engine)
        results, secs = blast([pay(c, sid, f"r{rnd}-{i}") for i, c in enumerate(clients)])
        total += secs
        no_errors(results)
        cnt = Counter(code_of(r) for r in results)
        assert cnt == {(200, None): 1, (409, "SESSION_FULL"): N - 1}, (rnd, cnt)
        check_invariants(engine)
        ok += 1
    record(request, f"AC2 名額1 重複{ROUNDS}回", ok, 0, total, f"每回 1 人搶到／SESSION_FULL {N - 1}")


def test_AC3_同一會員10個不同key同時報名_只1筆報名1筆付款(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    clients = [login(app, "m0@x.com") for _ in range(10)]
    results, secs = blast([pay(c, sid, f"k{i}") for i, c in enumerate(clients)])
    no_errors(results)
    cnt = Counter(code_of(r) for r in results)
    assert cnt == {(200, None): 1, (409, "ALREADY_ENROLLED"): 9}, cnt
    assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='enrolled'") == 1
    assert num(engine, "SELECT count(*) AS n FROM payment") == 1
    check_invariants(engine)
    record(request, "AC3 同會員10個key", 10, 0, secs, "1 成功／ALREADY_ENROLLED 9")


@pytest.mark.rule("R5")
def test_AC4_取消與新會員報名並行_新會員必SESSION_FULL_候補被遞補(cenv, request):
    """8.6「空位保留給候補」之後，epics 所列「新會員成功且候補不被遞補」不會發生；若出現代表 8.6 退化，須回報。
    候補者距開始 72 小時 > waitlist_cutoff_hours，才算有效候補。"""
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    newcomer = login(app, "m0@x.com")
    total = 0.0
    for i in range(ROUNDS):
        reset_session(engine)
        e1, _e2 = fill(engine, sid, 2, f"f{i}-")
        ((_, wait),) = waiters(engine, sid, [f"w{i}"])
        canceller = login(app, f"f{i}-0@x.com")
        results, secs = blast([lambda: canceller.post(f"{ENROLL}/{e1}/cancel"), pay(newcomer, sid, f"n{i}")])
        total += secs
        no_errors(results)
        cancel_res, pay_res = results
        assert code_of(cancel_res) == (200, None) and cancel_res.json()["refund_amount"] == 400, (i, cancel_res.text)
        assert code_of(pay_res) == (409, "SESSION_FULL"), (i, pay_res.text)
        assert status_of(engine, wait) == "pending_payment", i
        assert num(engine, f"SELECT count(*) AS n FROM enrollment WHERE status IN {OCCUPIED}") == 2, i
        assert num(engine, "SELECT count(*) AS n FROM payment WHERE type='refund' AND source_id IN (:a,:b)", a=e1, b=_e2) == 1, i
        check_invariants(engine)
    record(request, f"AC4 取消 vs 新會員報名 x{ROUNDS}", ROUNDS, 0, total, "每回：取消成功、新會員 SESSION_FULL、候補被遞補")


def test_N人同時加入候補_順位1到N無重複無跳號(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=1)
    fill(engine, sid, 1)
    clients = logins(app, members(0, N))
    results, secs = blast([lambda c=c: c.post(f"{SESSIONS}/{sid}/waitlist") for c in clients])
    no_errors(results)
    assert Counter(code_of(r) for r in results) == {(200, None): N}
    assert sorted(r.json()["position"] for r in results) == list(range(1, N + 1))
    assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='waitlisted'") == N
    check_invariants(engine)
    record(request, f"{N}人同時加入候補", N, 0, secs, "順位 1..N 無重複無跳號")


def test_同一會員連點10次加入候補_恰1筆有效報名(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=1)
    fill(engine, sid, 1)
    clients = [login(app, "m0@x.com") for _ in range(10)]
    results, secs = blast([lambda c=c: c.post(f"{SESSIONS}/{sid}/waitlist") for c in clients])
    no_errors(results)
    assert Counter(code_of(r) for r in results) == {(200, None): 1, (409, "ALREADY_ENROLLED"): 9}
    assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='waitlisted'") == 1
    check_invariants(engine)
    record(request, "同會員連點10次候補", 10, 0, secs, "1 成功／ALREADY_ENROLLED 9")


def test_同一報名10個請求同時取消_恰退款一次(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    (eid,) = fill(engine, sid, 1)
    clients = [login(app, "f0@x.com") for _ in range(10)]
    results, secs = blast([lambda c=c: c.post(f"{ENROLL}/{eid}/cancel") for c in clients])
    no_errors(results)
    assert Counter(code_of(r) for r in results) == {(200, None): 1, (422, "ENROLLMENT_NOT_CANCELLABLE"): 9}
    assert num(engine, "SELECT count(*) AS n FROM payment WHERE type='refund' AND source_id=:i", i=eid) == 1
    assert status_of(engine, eid) == "cancelled"
    check_invariants(engine)
    record(request, "同報名10次取消", 10, 0, secs, "1 成功／ENROLLMENT_NOT_CANCELLABLE 9，退款 1 筆")


def test_取消與停課並行_無死結_每位已報名者恰退款一次(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    ops = client(app, "ops_manager")
    total, cancel_first = 0.0, 0
    for i in range(ROUNDS):
        reset_session(engine)
        e1, e2 = fill(engine, sid, 2, f"f{i}-")
        canceller = login(app, f"f{i}-0@x.com")
        results, secs = blast([lambda: canceller.post(f"{ENROLL}/{e1}/cancel"), lambda: ops.post(f"{SESSIONS}/{sid}/cancel")])
        total += secs
        no_errors(results)
        cancel_res, stop_res = results
        assert code_of(stop_res) == (200, None), (i, stop_res.text)
        assert code_of(cancel_res) in {(200, None), (422, "ENROLLMENT_NOT_CANCELLABLE")}, (i, cancel_res.text)
        cancel_first += cancel_res.status_code == 200
        assert {status_of(engine, e1), status_of(engine, e2)} == {"cancelled"}, i
        assert num(engine, "SELECT count(*) AS n FROM payment WHERE type='refund' AND source_id IN (:a,:b)", a=e1, b=e2) == 2, i
        check_invariants(engine)
    record(request, f"取消 vs 停課 x{ROUNDS}", ROUNDS, 0, total, f"取消先 {cancel_first}／停課先 {ROUNDS - cancel_first}")


def test_點名標缺席與取消報名並行_結果自洽_無死結(cenv, request):
    """窗口內（開始前 20 分鐘）：結果只有「absent 且一筆違規、取消被拒」或「cancelled 且無違規、點名被拒」。"""
    app, engine, ids, c0, _, _ = setup(cenv, seat_limit=2)
    sid = add_session(engine, c0["id"], ids["c01"], ids["韻律教室"], "'2026-11-05 10:20+08'::timestamptz")
    coach = Principal("staff", ids["c01"], "coach")
    outcomes = Counter()
    total = 0.0
    for i in range(ROUNDS):
        reset_session(engine)
        (eid,) = fill(engine, sid, 1, f"f{i}-")
        canceller = login(app, f"f{i}-0@x.com")
        marks = [{"enrollment_id": eid, "result": "absent"}]
        results, secs = blast([
            lambda: canceller.post(f"{ENROLL}/{eid}/cancel"),
            lambda: courses_service.roll_call(app.state.engine, FixedClock(NOW), coach, sid, marks),
        ])
        total += secs
        cancel_res, roll = results
        assert not isinstance(roll, BaseException) or isinstance(roll, DomainError), repr(roll)
        assert cancel_res.status_code < 500, cancel_res.text
        violations = num(engine, "SELECT count(*) AS n FROM violation WHERE revoked = false")
        st = status_of(engine, eid)
        if st == "absent":
            assert code_of(cancel_res) == (422, "ENROLLMENT_NOT_CANCELLABLE") and not isinstance(roll, BaseException), i
            assert violations == 1, i
        else:
            assert st == "cancelled" and code_of(cancel_res) == (200, None), (i, st)
            assert isinstance(roll, DomainError) and roll.code == "ENROLLMENT_NOT_ROLLCALLABLE", (i, repr(roll))
            assert violations == 0, i
        outcomes[st] += 1
        check_invariants(engine)
    record(request, f"點名 vs 取消 x{ROUNDS}", ROUNDS, 0, total, f"點名先 {outcomes['absent']}／取消先 {outcomes['cancelled']}")


def test_點名標缺席與停課並行_無死結_結果自洽(cenv, request):
    """窗口內（開始前 20 分鐘，場次未開始）：教練標 e1 缺席、營運主管停課同時。停課一律成功（只動 enrolled／waitlisted／pending_payment）。
    停課先：點名被拒 `SESSION_NOT_OPEN`，兩筆皆 cancelled 且各退款一次、無違規；
    點名先：e1 維持 absent（有一筆違規、不退款），e2 被停課取消並退款一次。"""
    app, engine, ids, c0, _, _ = setup(cenv, seat_limit=2)
    sid = add_session(engine, c0["id"], ids["c01"], ids["韻律教室"], "'2026-11-05 10:20+08'::timestamptz")
    ops = client(app, "ops_manager")
    coach = Principal("staff", ids["c01"], "coach")
    outcomes = Counter()
    total = 0.0
    for i in range(ROUNDS):
        reset_session(engine)
        e1, e2 = fill(engine, sid, 2, f"f{i}-")
        marks = [{"enrollment_id": e1, "result": "absent"}]
        results, secs = blast([
            lambda: ops.post(f"{SESSIONS}/{sid}/cancel"),
            lambda: courses_service.roll_call(app.state.engine, FixedClock(NOW), coach, sid, marks),
        ])
        total += secs
        stop_res, roll = results
        assert not isinstance(stop_res, BaseException), repr(stop_res)
        assert not isinstance(roll, BaseException) or isinstance(roll, DomainError), repr(roll)
        assert code_of(stop_res) == (200, None), (i, stop_res.text)
        violations = num(engine, "SELECT count(*) AS n FROM violation WHERE revoked = false")
        refunds = lambda e: num(engine, "SELECT count(*) AS n FROM payment WHERE type='refund' AND source_id=:i", i=e)  # noqa: E731
        if isinstance(roll, DomainError):
            assert roll.code == "SESSION_NOT_OPEN", (i, repr(roll))
            assert {status_of(engine, e1), status_of(engine, e2)} == {"cancelled"}, i
            assert (refunds(e1), refunds(e2)) == (1, 1) and violations == 0, i
            outcomes["stop_first"] += 1
        else:
            assert status_of(engine, e1) == "absent" and status_of(engine, e2) == "cancelled", i
            assert (refunds(e1), refunds(e2)) == (0, 1) and violations == 1, i
            outcomes["roll_first"] += 1
        check_invariants(engine)
    record(request, f"點名 vs 停課 x{ROUNDS}", ROUNDS, 0, total, f"點名先 {outcomes['roll_first']}／停課先 {outcomes['stop_first']}")


def test_取消與新候補加入並行_無死結_不超額(cenv, request):
    app, engine, ids, _, sid, _ = setup(cenv, seat_limit=2)
    joiners = logins(app, members(0, 5))
    total = 0.0
    for i in range(ROUNDS):
        reset_session(engine)
        e1, _e2 = fill(engine, sid, 2, f"f{i}-")
        ((_, wait),) = waiters(engine, sid, [f"w{i}"])
        canceller = login(app, f"f{i}-0@x.com")
        fns = [lambda: canceller.post(f"{ENROLL}/{e1}/cancel")] + [lambda c=c: c.post(f"{SESSIONS}/{sid}/waitlist") for c in joiners]
        results, secs = blast(fns)
        total += secs
        no_errors(results)
        assert code_of(results[0]) == (200, None), (i, results[0].text)
        assert [code_of(r) for r in results[1:]] == [(200, None)] * 5, (i, [r.text for r in results[1:]])
        assert status_of(engine, wait) == "pending_payment", i
        assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='waitlisted'") == 5, i
        assert waitlist_positions(engine, sid) == [1, 2, 3, 4, 5], i  # 順位依 (enrolled_at, id) 派生，無重複、無跳號
        assert num(engine, f"SELECT count(*) AS n FROM enrollment WHERE status IN {OCCUPIED}") == 2, i
        check_invariants(engine)
    record(request, f"取消 vs 5人加入候補 x{ROUNDS}", ROUNDS, 0, total, "每回候補順位 1..5 無重複")


def _coach(engine, username: str) -> int:
    with engine.begin() as c:
        return c.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:u,'coach','0900000000',:u,:h) RETURNING id"),
            {"u": username, "h": hash_password(PW)},
        ).scalar_one()


def _no_overlap(engine) -> None:
    bad = rows(engine, """SELECT a.id FROM course_session a JOIN course_session b ON a.id<b.id AND a.status='open' AND b.status='open'
        AND tstzrange(a.start_at,a.end_at) && tstzrange(b.start_at,b.end_at)
        AND (a.coach_id=b.coach_id OR a.classroom_id=b.classroom_id)""")
    assert bad == [], f"教練或教室時段重疊 {bad}"


def test_兩個PATCH同時把不同課程改成同一教練_恰一個成功_無重疊(cenv, request):
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    c03 = _coach(engine, "c03")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    y = make(ops, ids, name="Y課", coach_id=c03, classroom_id=ids["小教室"])
    add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    add_session(engine, y["id"], c03, ids["小教室"], T1)
    c1, c2 = client(app, "ops_manager"), client(app, "ops_manager")
    results, secs = blast([
        lambda: c1.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": ids["c02"]}),
        lambda: c2.patch(f"/api/v1/courses/{y['id']}", json={"coach_id": ids["c02"]}),
    ])
    no_errors(results)
    assert Counter(code_of(r) for r in results) == {(200, None): 1, (409, "COURSE_SCHEDULE_CONFLICT"): 1}, [r.text for r in results]
    _no_overlap(engine)
    record(request, "兩PATCH改同一教練（不同課程）", 2, 0, secs, "1 成功／COURSE_SCHEDULE_CONFLICT 1")


def test_兩門課同時互換教練_兩邊都被擋成COURSE_SCHEDULE_CONFLICT_無500_場次不變(cenv, request):
    """課程1 乙→丙、課程2 丙→乙，同一時段：不論先後都會撞到對方的舊場次，序列化後兩者皆 409。
    只鎖「新」教練時雙方鎖的是不同列、不排隊，寫入時互等對方的舊場次而死結（500）；須鎖舊＋新教練。"""
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    c03 = _coach(engine, "c03")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    y = make(ops, ids, name="Y課", coach_id=c03, classroom_id=ids["小教室"])
    sx = add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    sy = add_session(engine, y["id"], c03, ids["小教室"], T1)
    c1, c2 = client(app, "ops_manager"), client(app, "ops_manager")
    total = 0.0
    for i in range(ROUNDS):
        results, secs = blast([
            lambda: c1.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": c03}),
            lambda: c2.patch(f"/api/v1/courses/{y['id']}", json={"coach_id": ids["c01"]}),
        ])
        total += secs
        no_errors(results)
        assert [code_of(r) for r in results] == [(409, "COURSE_SCHEDULE_CONFLICT")] * 2, (i, [r.text for r in results])
        assert courses_session_coaches(engine, sx, sy) == (ids["c01"], c03), i
        _no_overlap(engine)
    record(request, f"兩門課互換教練 x{ROUNDS}", ROUNDS, 0, total, "每回兩者皆 COURSE_SCHEDULE_CONFLICT，無死結")


def courses_session_coaches(engine, *session_ids) -> tuple:
    return tuple(rows(engine, "SELECT coach_id FROM course_session WHERE id=:i", i=i)[0]["coach_id"] for i in session_ids)


def test_同一課程兩個PATCH同時改成不同教練_無死結_教練一致無重疊(cenv, request):
    """課程列鎖使兩個 PATCH 排隊：預期兩者皆 200（後者覆蓋），或其中一個 409 `COURSE_SCHEDULE_CONFLICT`；
    最終課程教練為兩者之一，且場次教練與課程一致、無時段重疊。"""
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    c03 = _coach(engine, "c03")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    c1, c2 = client(app, "ops_manager"), client(app, "ops_manager")
    both_ok, total = 0, 0.0
    for i in range(ROUNDS):
        with engine.begin() as c:
            c.execute(text("UPDATE course SET coach_id=:c WHERE id=:x"), {"c": ids["c01"], "x": x["id"]})
            c.execute(text("UPDATE course_session SET coach_id=:c WHERE course_id=:x"), {"c": ids["c01"], "x": x["id"]})
        results, secs = blast([
            lambda: c1.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": ids["c02"]}),
            lambda: c2.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": c03}),
        ])
        total += secs
        no_errors(results)
        codes = [code_of(r) for r in results]
        assert all(c in {(200, None), (409, "COURSE_SCHEDULE_CONFLICT")} for c in codes) and (200, None) in codes, (i, [r.text for r in results])
        both_ok += codes.count((200, None)) == 2
        final = rows(engine, "SELECT coach_id FROM course WHERE id=:x", x=x["id"])[0]["coach_id"]
        assert final in {ids["c02"], c03}, i
        assert rows(engine, "SELECT 1 FROM course_session WHERE course_id=:x AND coach_id<>:c", x=x["id"], c=final) == [], i
        _no_overlap(engine)
    record(request, f"同課程兩PATCH改不同教練 x{ROUNDS}", ROUNDS, 0, total, f"雙成功 {both_ok}／其一衝突 {ROUNDS - both_ok}")


def test_PATCH改教練與新增場次並行_恰一個成功_無重疊(cenv, request):
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    w = make(ops, ids, name="W課", coach_id=ids["c02"], classroom_id=ids["小教室"])
    add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    c1, c2 = client(app, "ops_manager"), client(app, "ops_manager")
    body = {"start_at": "2026-11-09T10:00:00+08:00", "end_at": "2026-11-09T11:00:00+08:00"}
    results, secs = blast([
        lambda: c1.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": ids["c02"]}),
        lambda: c2.post(f"/api/v1/courses/{w['id']}/sessions", json=body),
    ])
    no_errors(results)
    assert Counter(code_of(r) for r in results) in (
        Counter({(200, None): 1, (409, "COURSE_SCHEDULE_CONFLICT"): 1}),
        Counter({(201, None): 1, (409, "COURSE_SCHEDULE_CONFLICT"): 1}),
    ), [r.text for r in results]
    _no_overlap(engine)
    record(request, "PATCH改教練 vs 新增場次", 2, 0, secs, "1 成功／COURSE_SCHEDULE_CONFLICT 1")


@pytest.mark.parametrize("op, table, which", [
    ("post", "staff", "目前教練"), ("post", "venue", "目前教室"),
    ("patch_coach", "staff", "舊教練"), ("patch_coach", "staff", "新教練"),
    ("patch_room", "venue", "舊教室"), ("patch_room", "venue", "新教室"),
])
def test_排程鎖_新增場次與改教練教室必須先鎖相關教練教室列(cenv, op, table, which):
    """決定性驗證（不靠時序）：另一交易持有該 staff／venue 列的 FOR NO KEY UPDATE（不擋外鍵檢查的 KEY SHARE，只擋同樣要 FOR UPDATE 的人）時，請求必須被擋住，放鎖後才完成。
    PATCH 要鎖「舊＋新」，只鎖新的話兩門課互換教練不會排隊；POST 要鎖課程目前的教練與教室。"""
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    target = {
        ("post", "目前教練"): ids["c01"], ("post", "目前教室"): ids["韻律教室"],
        ("patch_coach", "舊教練"): ids["c01"], ("patch_coach", "新教練"): ids["c02"],
        ("patch_room", "舊教室"): ids["韻律教室"], ("patch_room", "新教室"): ids["小教室"],
    }[(op, which)]
    c = client(app, "ops_manager")
    call = {
        "post": lambda: c.post(f"/api/v1/courses/{x['id']}/sessions",
                               json={"start_at": "2026-11-10T10:00:00+08:00", "end_at": "2026-11-10T11:00:00+08:00"}),
        "patch_coach": lambda: c.patch(f"/api/v1/courses/{x['id']}", json={"coach_id": ids["c02"]}),
        "patch_room": lambda: c.patch(f"/api/v1/courses/{x['id']}", json={"classroom_id": ids["小教室"]}),
    }[op]
    with engine.connect() as holder, ThreadPoolExecutor(1) as pool:
        holder.execute(text(f"SELECT id FROM {table} WHERE id = :i FOR NO KEY UPDATE"), {"i": target})
        fut = pool.submit(call)
        time.sleep(0.8)
        blocked = not fut.done()
        holder.rollback()
        res = fut.result(timeout=15)
    assert blocked, f"{op} 沒有等待{which}的列鎖（應先鎖 course → staff → venue）"
    assert res.status_code in (200, 201), res.text


def test_同課程PATCH改教室與新增場次並行_都不假404_場次教室與課程一致(cenv, request):
    """update_course 與 create_session 同鎖課程列：兩者不再因 JOIN 被濾掉而假 404。
    時段不重疊，預期皆成功（PATCH 200、新增 201）；最終所有 open 場次教室與課程一致。"""
    app, engine, ids, *_ = setup(cenv)
    ops = client(app, "ops_manager")
    x = make(ops, ids, name="X課", coach_id=ids["c01"], classroom_id=ids["韻律教室"])
    keep = add_session(engine, x["id"], ids["c01"], ids["韻律教室"], T1)
    c1, c2 = client(app, "ops_manager"), client(app, "ops_manager")
    body = {"start_at": "2026-11-10T10:00:00+08:00", "end_at": "2026-11-10T11:00:00+08:00"}
    total = 0.0
    for i in range(ROUNDS):
        with engine.begin() as c:
            c.execute(text("DELETE FROM course_session WHERE course_id=:x AND id<>:k"), {"x": x["id"], "k": keep})
            c.execute(text("UPDATE course SET classroom_id=:r WHERE id=:x"), {"r": ids["韻律教室"], "x": x["id"]})
            c.execute(text("UPDATE course_session SET classroom_id=:r WHERE id=:k"), {"r": ids["韻律教室"], "k": keep})
        results, secs = blast([
            lambda: c1.patch(f"/api/v1/courses/{x['id']}", json={"classroom_id": ids["小教室"]}),
            lambda: c2.post(f"/api/v1/courses/{x['id']}/sessions", json=body),
        ])
        total += secs
        no_errors(results)
        assert [code_of(r) for r in results] == [(200, None), (201, None)], (i, [r.text for r in results])
        assert rows(engine, "SELECT 1 FROM course_session WHERE course_id=:x AND status='open' AND classroom_id<>:r",
                    x=x["id"], r=ids["小教室"]) == [], i
        assert num(engine, "SELECT count(*) AS n FROM course_session WHERE course_id=:x", x=x["id"]) == 2, i
        _no_overlap(engine)
    record(request, f"同課程PATCH改教室 vs 新增場次 x{ROUNDS}", ROUNDS, 0, total, "皆成功（200／201），無假 404")


def test_課程下架與報名並行_成功或COURSE_INACTIVE_不超額(cenv, request):
    """決定不在報名路徑鎖課程列（deferred-work 8.3 條目）：下架瞬間仍可能有一筆報名成功，後果輕；只驗不超額、不 5xx。"""
    app, engine, ids, c0, sid, _ = setup(cenv, seat_limit=2)
    ops = client(app, "ops_manager")
    member = login(app, "m0@x.com")
    outcomes = Counter()
    total = 0.0
    for i in range(ROUNDS):
        reset_session(engine)
        results, secs = blast([pay(member, sid, f"k{i}"), lambda: ops.patch(f"/api/v1/courses/{c0['id']}", json={"status": "inactive"})])
        total += secs
        no_errors(results)
        pay_res, patch_res = results
        assert code_of(patch_res) == (200, None), (i, patch_res.text)
        assert code_of(pay_res) in {(200, None), (422, "COURSE_INACTIVE")}, (i, pay_res.text)
        assert num(engine, "SELECT count(*) AS n FROM enrollment WHERE status='enrolled'") == (1 if pay_res.status_code == 200 else 0), i
        check_invariants(engine)
        outcomes[pay_res.status_code] += 1
    record(request, f"下架 vs 報名 x{ROUNDS}", ROUNDS, 0, total, f"報名成功 {outcomes[200]}／COURSE_INACTIVE {outcomes[422]}")
