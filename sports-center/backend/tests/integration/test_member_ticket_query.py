"""Story 5.10：查詢會員票券與入場紀錄（GET /member-tickets/me、/entries/me、/counter/members/{member_no}/tickets）。"""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

from app.platform.clock import FixedClock
from tests.integration.test_entry_scan import NOW, TZ, base, give
from tests.integration.test_ticket_types import client, env  # noqa: F401  (env 為 fixture)
from tests.integration.test_venue_capacity import new_member

pytestmark = pytest.mark.integration

TICKETS = "/api/v1/member-tickets/me"
ENTRIES = "/api/v1/entries/me"


def four_tickets(engine, ids):
    """計次卡剩 7、月票、已用完單次票、已過期計次卡（建立順序即 epics 範例順序）。"""
    return [
        give(engine, ids, kind="punch_card", remaining=7, end=date(2026, 12, 4)),
        give(engine, ids, kind="monthly", remaining=None, end=date(2026, 12, 20)),
        give(engine, ids, kind="single", remaining=0, end=date(2026, 12, 25)),
        give(engine, ids, kind="punch_card", remaining=5, end=date(2026, 11, 4)),
    ]


def test_四種狀態與欄位_依排序規則(env):
    app, engine, ids, no, fd = base(env)
    t = four_tickets(engine, ids)
    res = client(app, "member").get(TICKETS)
    assert res.status_code == 200, res.text
    rows = res.json()
    assert [r["effective_status"] for r in rows] == ["active", "active", "exhausted", "expired"]
    assert [r["id"] for r in rows] == [t[0], t[1], t[2], t[3]]
    punch, monthly = rows[0], rows[1]
    assert punch["remaining_uses"] == 7 and punch["end_date"] == "2026-12-04" and punch["start_date"] == "2026-11-04"
    assert punch["ticket_name"] == "健身房10次卡" and punch["venue_name"] == "健身房" and punch["kind"] == "punch_card"
    assert monthly["remaining_uses"] is None and monthly["total_uses"] is None  # 月票：前端顯示「不限」


def test_排序_有效者早到期在前_失效者晚到期在前_同日id遞減(env):
    app, engine, ids, no, fd = base(env)
    a = give(engine, ids, remaining=3, end=date(2026, 12, 20))
    b = give(engine, ids, remaining=3, end=date(2026, 12, 4))
    c = give(engine, ids, remaining=3, end=date(2026, 12, 4))  # 與 b 同日，id 較大在前
    x = give(engine, ids, remaining=3, end=date(2026, 11, 1))  # 已過期
    y = give(engine, ids, remaining=3, end=date(2026, 11, 3))  # 已過期、較晚到期
    z = give(engine, ids, remaining=3, end=date(2026, 12, 30), status="refunded")
    rows = client(app, "member").get(TICKETS).json()
    assert [r["id"] for r in rows] == [c, b, a, z, y, x]
    assert [r["effective_status"] for r in rows] == ["active"] * 3 + ["refunded", "expired", "expired"]


def test_到期日隔天讀取時即失效_不靠排程(env):
    app, engine, ids, no, fd = base(env, datetime(2026, 12, 4, 23, 59, tzinfo=TZ))
    give(engine, ids, remaining=3, end=date(2026, 12, 4))
    assert client(app, "member").get(TICKETS).json()[0]["effective_status"] == "active"  # 到期日當天仍有效
    app.state.clock.set(datetime(2026, 12, 5, 0, 0, tzinfo=TZ))
    m = client(app, "member")
    assert m.get(TICKETS).json()[0]["effective_status"] == "expired"


def test_已退費票券狀態為refunded(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3, status="refunded")
    assert client(app, "member").get(TICKETS).json()[0]["effective_status"] == "refunded"


def test_無票券回空陣列(env):
    app, engine, ids, no, fd = base(env)
    assert client(app, "member").get(TICKETS).json() == []
    assert client(app, "member").get(ENTRIES).json() == []


def add_entries(engine, venue_id, n):
    """直接插入 n 筆已離場的入場紀錄（每筆間隔 1 天，entry_at 遞增）；最後一筆不離場。"""
    with engine.begin() as c:
        mid = c.execute(text("SELECT id FROM member ORDER BY id LIMIT 1")).scalar()
        tid = c.execute(text("SELECT id FROM member_ticket ORDER BY id LIMIT 1")).scalar()
        for i in range(n):
            at = NOW - timedelta(days=n - i)
            out = None if i == n - 1 else at + timedelta(hours=1)
            c.execute(
                text("INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at,exit_at) VALUES (:m,:t,:v,:a,:o)"),
                {"m": mid, "t": tid, "v": venue_id, "a": at, "o": out},
            )


def test_入場紀錄_最近10筆遞減_含場地與離場(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, kind="monthly", remaining=None)
    add_entries(engine, ids["健身房"], 12)
    m = client(app, "member")
    rows = m.get(ENTRIES + "?limit=10").json()
    assert len(rows) == 10
    times = [r["entry_at"] for r in rows]
    assert times == sorted(times, reverse=True)
    assert rows[0]["venue_name"] == "健身房" and rows[0]["exit_at"] is None  # 最新一筆尚未離場
    assert rows[1]["exit_at"] is not None
    assert len(m.get(ENTRIES).json()) == 10  # 預設 10 筆
    assert len(m.get(ENTRIES + "?limit=12").json()) == 12


@pytest.mark.parametrize("limit", ["0", "51", "-1", "abc"])
def test_入場紀錄_limit超出範圍回400(env, limit):
    app, *_ = base(env)
    assert client(app, "member").get(f"{ENTRIES}?limit={limit}").status_code == 400


def test_只看到自己的票券與入場(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3)
    add_entries(engine, ids["健身房"], 2)
    other = new_member(engine, ids, "健身房", 1)  # 另一位會員：有月票、無入場
    with engine.begin() as c:
        mid = c.execute(text("SELECT id FROM member WHERE member_no=:n"), {"n": other}).scalar()
        c.execute(text("UPDATE member SET password_hash=(SELECT password_hash FROM member WHERE email='m@x.com'), email='b@x.com' WHERE id=:i"), {"i": mid})
    b = client(app, "guest")
    assert b.post("/api/v1/auth/member/login", json={"email": "b@x.com", "password": "Abc12345"}).status_code == 200
    assert len(b.get(TICKETS).json()) == 1 and b.get(TICKETS).json()[0]["kind"] == "monthly"
    assert b.get(ENTRIES).json() == []
    assert len(client(app, "member").get(TICKETS).json()) == 1
    assert len(client(app, "member").get(ENTRIES).json()) == 2


@pytest.mark.parametrize("url", [TICKETS, ENTRIES])
def test_訪客401_員工403(env, url):
    app, *_ = base(env)
    assert client(app, "guest").get(url).status_code == 401
    assert client(app, "front_desk").get(url).status_code == 403


def test_卡片端點_只列有效票_依到期日(env):
    app, engine, ids, no, fd = base(env)
    t = four_tickets(engine, ids)
    give(engine, ids, remaining=3, end=date(2026, 12, 30), status="refunded")
    res = fd.get(f"/api/v1/counter/members/{no}/tickets")
    assert res.status_code == 200, res.text
    assert [r["id"] for r in res.json()] == [t[0], t[1]]
    assert {r["effective_status"] for r in res.json()} == {"active"}
    assert fd.get(f"/api/v1/counter/members/{no.lower()}/tickets").status_code == 200  # 編號不分大小寫


def test_卡片端點_無有效票回空陣列_不存在會員404_無權限403(env):
    app, engine, ids, no, fd = base(env)
    give(engine, ids, remaining=3, end=date(2026, 11, 1))  # 已過期
    assert fd.get(f"/api/v1/counter/members/{no}/tickets").json() == []
    assert fd.get("/api/v1/counter/members/M999999/tickets").status_code == 404
    assert client(app, "guest").get(f"/api/v1/counter/members/{no}/tickets").status_code == 401
    for who in ("member", "coach", "ops_manager"):
        assert client(app, who).get(f"/api/v1/counter/members/{no}/tickets").status_code == 403, who
