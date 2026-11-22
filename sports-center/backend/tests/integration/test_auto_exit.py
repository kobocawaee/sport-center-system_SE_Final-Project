"""Story 5.8：閉館自動離場 job `auto_exit_at_closing`（經 run_due_jobs）。"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.access import jobs
from app.modules.access.jobs import AUTO_EXIT_JOB, closing_at
from app.platform.scheduler import JobRegistry, run_due_jobs
from tests.integration.test_entry_scan import NOW, base, give, jump, rows, scan
from tests.integration.test_ticket_types import env  # noqa: F401  (env 為 fixture)
from tests.integration.test_venue_capacity import new_member

pytestmark = pytest.mark.integration
TZ = ZoneInfo("Asia/Taipei")


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=TZ)


def tick(engine, now):
    reg = JobRegistry()
    reg.register(AUTO_EXIT_JOB)
    return run_due_jobs(now, engine, reg).jobs[0]


def add_entry(engine, ids, venue, i, entry_at, *, kind="punch_card", left=5):
    """建一位會員與一張票（`left` 為入場後的剩餘次數），並直接插入一筆未離場的入場紀錄；回傳 entry id。"""
    no = new_member(engine, ids, venue, i, with_ticket=False)
    with engine.begin() as c:
        mid = c.execute(text("SELECT id FROM member WHERE member_no=:n"), {"n": no}).scalar()
        tid = c.execute(text("SELECT id FROM ticket_type ORDER BY id LIMIT 1")).scalar()
        total = None if kind == "monthly" else (1 if kind == "single" else max(left, 3))
        mt = c.execute(
            text(
                "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
                "status,amount_payable,created_at) VALUES (:m,:t,:v,:k,:tot,:r,:s,:e,'active',100,:now) RETURNING id"
            ),
            {"m": mid, "t": tid, "v": ids[venue], "k": kind, "tot": total, "r": None if kind == "monthly" else left,
             "s": date(2026, 10, 1), "e": date(2026, 12, 31), "now": NOW},
        ).scalar()
        return c.execute(
            text("INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at) VALUES (:m,:t,:v,:at) RETURNING id"),
            {"m": mid, "t": mt, "v": ids[venue], "at": entry_at},
        ).scalar()


def entry_of(engine, eid):
    return rows(engine, f"SELECT * FROM entry WHERE id={eid}")[0]


def uses_of(engine, eid):
    return rows(
        engine,
        f"SELECT t.remaining_uses FROM member_ticket t JOIN entry e ON e.member_ticket_id=t.id WHERE e.id={eid}",
    )[0]["remaining_uses"]


def open_count(engine, venue_id):
    return rows(engine, f"SELECT count(*) AS n FROM entry WHERE venue_id={venue_id} AND exit_at IS NULL")[0]["n"]


@pytest.mark.rule("R15")
def test_閉館前不動_閉館當下全部補登_人數歸零(env):
    app, engine, ids, no, fd = base(env)
    eids = [add_entry(engine, ids, "健身房", i, at(5, h, m)) for i, (h, m) in enumerate([(19, 0), (20, 0), (21, 30)])]
    r = tick(engine, at(5, 21, 59))
    assert (r.processed, r.failed) == (0, 0)
    assert open_count(engine, ids["健身房"]) == 3
    r = tick(engine, at(5, 22, 0))
    assert (r.processed, r.failed) == (3, 0)
    assert all(entry_of(engine, e)["exit_at"] == at(5, 22) for e in eids)
    assert open_count(engine, ids["健身房"]) == 0


@pytest.mark.rule("R3")
@pytest.mark.rule("R15")
def test_計次卡依時數加扣_不足扣到0不追繳(env):
    app, engine, ids, no, fd = base(env)
    a = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    b = add_entry(engine, ids, "健身房", 2, at(5, 19), left=1)
    r = tick(engine, at(5, 22))  # 計費 3 小時，再加扣 2
    assert (r.processed, r.failed) == (2, 0)
    assert (uses_of(engine, a), uses_of(engine, b)) == (3, 0)


def test_單次票與月票(env):
    app, engine, ids, no, fd = base(env)
    s = add_entry(engine, ids, "健身房", 1, at(5, 19), kind="single", left=0)
    m = add_entry(engine, ids, "健身房", 2, at(5, 19), kind="monthly")
    r = tick(engine, at(5, 22))
    assert (r.processed, r.failed) == (2, 0)
    assert (uses_of(engine, s), uses_of(engine, m)) == (0, None)


@pytest.mark.rule("R15")
def test_隔天補跑_exit_at仍為入場日閉館時間(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    assert tick(engine, at(6, 9)).processed == 1
    assert entry_of(engine, e)["exit_at"] == at(5, 22)
    assert uses_of(engine, e) == 3


@pytest.mark.rule("R15")
def test_已手動離場的不變(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    with engine.begin() as c:
        c.execute(text("UPDATE entry SET exit_at = :at WHERE id = :id"), {"at": at(5, 21), "id": e})
    assert tick(engine, at(5, 22)).processed == 0
    assert entry_of(engine, e)["exit_at"] == at(5, 21) and uses_of(engine, e) == 5


@pytest.mark.rule("R15")
def test_冪等_再跑一次無變化(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    assert tick(engine, at(5, 22)).processed == 1
    again = tick(engine, at(5, 22, 1))
    assert (again.processed, again.failed) == (0, 0)
    assert entry_of(engine, e)["exit_at"] == at(5, 22) and uses_of(engine, e) == 3


@pytest.mark.rule("R15")
def test_兩場地各依自己的閉館時間(env):
    app, engine, ids, no, fd = base(env)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET close_time='21:00' WHERE name='泳池'"))
    g = add_entry(engine, ids, "健身房", 1, at(5, 19))
    p = add_entry(engine, ids, "泳池", 2, at(5, 19))
    assert tick(engine, at(5, 21, 30)).processed == 1
    assert entry_of(engine, g)["exit_at"] is None
    assert entry_of(engine, p)["exit_at"] == at(5, 21)


@pytest.mark.rule("R15")
def test_閉館時間早於入場時間_exit_at取entry_at_計1小時(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 21, 30), left=5)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET close_time='21:00' WHERE name='健身房'"))  # 開放時間被改過
    assert tick(engine, at(5, 22)).processed == 1
    assert entry_of(engine, e)["exit_at"] == at(5, 21, 30) and uses_of(engine, e) == 5


@pytest.mark.rule("R15")
def test_閉館後次日再入場不被ALREADY_INSIDE擋住(env):
    app, engine, ids, no, fd = base(env, now=at(5, 19))  # 19:00 入場，閉館計費 3 小時
    give(engine, ids, remaining=6, end=date(2026, 11, 6))  # 入場後剩 5，閉館加扣 2 後剩 3，次日仍可入場
    assert scan(fd, ids["健身房"], no).status_code == 201
    assert tick(engine, at(5, 22)).processed == 1
    fd = jump(app, at(6, 10))
    res = scan(fd, ids["健身房"], no)
    assert res.status_code == 201, res.text
    first, second = rows(engine, "SELECT * FROM entry ORDER BY id")
    assert first["exit_at"] == at(5, 22) and second["exit_at"] is None


def test_鎖內重查_閉館時間未到或已離場_handle直接返回(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    with Session(engine) as s, s.begin():
        jobs.handle(s, e, at(5, 21, 59))  # 閉館時間未到
    assert entry_of(engine, e)["exit_at"] is None and uses_of(engine, e) == 5
    with engine.begin() as c:
        c.execute(text("UPDATE entry SET exit_at = :at WHERE id = :id"), {"at": at(5, 20), "id": e})
    with Session(engine) as s, s.begin():
        jobs.handle(s, e, at(5, 22))  # 已被手動離場
    assert entry_of(engine, e)["exit_at"] == at(5, 20) and uses_of(engine, e) == 5


def test_逐筆交易_一筆失敗不影響其他(env, monkeypatch):
    app, engine, ids, no, fd = base(env)
    bad = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    good = add_entry(engine, ids, "健身房", 2, at(5, 19), left=5)
    real = jobs.settle_exit

    def flaky(uow, entry, exit_at):
        result = real(uow, entry, exit_at)
        if entry["id"] == bad:
            raise RuntimeError("boom")  # 已扣次後才拋錯，應整筆回滾
        return result

    monkeypatch.setattr(jobs, "settle_exit", flaky)
    r = tick(engine, at(5, 22))
    assert (r.processed, r.failed) == (1, 1)
    assert entry_of(engine, bad)["exit_at"] is None and uses_of(engine, bad) == 5
    assert entry_of(engine, good)["exit_at"] == at(5, 22) and uses_of(engine, good) == 3


def test_鎖內重查_entry被他人鎖住_SKIP_LOCKED直接返回(env):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    with Session(engine) as holder, holder.begin():
        # 另一條連線只鎖 entry（不鎖 member），模擬 find_due 之後 entry 被他人持鎖
        holder.execute(text("SELECT id FROM entry WHERE id = :id FOR UPDATE"), {"id": e})
        with Session(engine) as s, s.begin():
            s.execute(text("SET LOCAL lock_timeout = '2s'"))  # 若退化成等鎖，會在此逾時失敗而不是卡住
            jobs.handle(s, e, at(5, 22))
    assert entry_of(engine, e)["exit_at"] is None and uses_of(engine, e) == 5


@pytest.mark.parametrize("status", ["maintenance", "disabled"])
@pytest.mark.rule("R15")
def test_維修中或停用的場地一樣補登離場(env, status):
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET status = :s WHERE name = '健身房'"), {"s": status})
    r = tick(engine, at(5, 22))
    assert (r.processed, r.failed) == (1, 0)
    assert entry_of(engine, e)["exit_at"] == at(5, 22) and uses_of(engine, e) == 3


@pytest.mark.rule("R15")
def test_台北清晨入場_預篩依台北日期_閉館前不處理_閉館後補登(env):
    app, engine, ids, no, fd = base(env)
    # 台北 11-05 07:00 ＝ UTC 11-04 23:00：若以 UTC（或 session 時區）取日期，會誤用 11-04 的閉館時間
    e = add_entry(engine, ids, "健身房", 1, at(5, 7), left=5)
    r = tick(engine, at(5, 21, 59))
    assert (r.processed, r.failed) == (0, 0)
    assert entry_of(engine, e)["exit_at"] is None
    r = tick(engine, at(5, 22))
    assert (r.processed, r.failed) == (1, 0)
    assert entry_of(engine, e)["exit_at"] == at(5, 22)


def test_main註冊的是真實job_不是空殼(env):
    """經 create_app 註冊到全域 registry 的 job（dev 的「觸發 tick」與背景排程實際使用的那份）。"""
    app, engine, ids, no, fd = base(env)
    e = add_entry(engine, ids, "健身房", 1, at(5, 19), left=5)
    result = run_due_jobs(at(5, 22), engine)  # 不傳 registry：用全域那份
    job = next(j for j in result.jobs if j.name == "auto_exit_at_closing")
    assert (job.processed, job.failed) == (1, 0)
    assert entry_of(engine, e)["exit_at"] == at(5, 22)


@pytest.mark.rule("R15")
def test_closing_at_入場日台北日期加閉館時間():
    assert closing_at(at(5, 19), time(22, 0)) == at(5, 22)
    assert closing_at(at(6, 0, 30), time(22, 0)) == at(6, 22)  # 台北 11-06 00:30 入場，入場日是 11-06
    assert closing_at(at(5, 19) + timedelta(days=1), time(21, 30)) == at(6, 21, 30)
