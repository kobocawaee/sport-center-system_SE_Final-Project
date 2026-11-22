"""Story 5.2：member_ticket 約束、有效狀態（SQL 函式與 Python 逐列一致）、票種異動不影響已售出票券。"""
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.domain.ticket_status import effective_status
from app.platform.clock import taipei_date
from tests.integration.test_ticket_types import URL, client, env, make  # noqa: F401  (env 為 fixture)

pytestmark = pytest.mark.integration

_INSERT = text(
    "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, "
    "start_date, end_date, status, amount_payable, created_at) "
    "VALUES (:member_id, :ticket_type_id, :venue_id, :kind, :total_uses, :remaining_uses, "
    ":start_date, :end_date, :status, :amount_payable, now()) RETURNING id"
)


def insert_ticket(conn, ids, **over) -> int:
    row = {
        "member_id": over.pop("member_id"), "ticket_type_id": over.pop("ticket_type_id"),
        "venue_id": ids["健身房"], "kind": "punch_card", "total_uses": 10, "remaining_uses": 3,
        "start_date": date(2026, 9, 6), "end_date": date(2026, 12, 4), "status": "active",
        "amount_payable": 900, **over,
    }
    return conn.execute(_INSERT, row).scalar_one()


def member_id(engine) -> int:
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM member LIMIT 1")).scalar_one()


@pytest.mark.rule("R12")
@pytest.mark.rule("R3")
def test_SQL函式與Python有效狀態逐列一致(env):
    app, engine, ids = env
    tt = make(client(app, "ops_manager"), ids)
    mid = member_id(engine)
    cases = [
        dict(),  # 計次卡剩 3
        dict(remaining_uses=0),
        dict(remaining_uses=10),
        dict(kind="monthly", total_uses=None, remaining_uses=None),
        dict(kind="single", total_uses=1, remaining_uses=1),
        dict(kind="single", total_uses=1, remaining_uses=0),
        dict(status="refunded"),
        dict(status="refunded", remaining_uses=0),
        dict(end_date=date(2026, 12, 3)),
        dict(end_date=date(2026, 12, 5)),
        dict(end_date=date(2026, 12, 3), remaining_uses=0),
        dict(kind="monthly", total_uses=None, remaining_uses=None, end_date=date(2026, 12, 3)),
        dict(kind="monthly", total_uses=None, remaining_uses=None, status="refunded"),
    ]
    with engine.begin() as c:
        for over in cases:
            insert_ticket(c, ids, member_id=mid, ticket_type_id=tt["id"], **over)
    seen = set()
    for today in (date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 5)):
        with engine.connect() as c:
            rows = c.execute(text("SELECT * FROM member_ticket_effective(:d) ORDER BY id"), {"d": today}).mappings().all()
        assert len(rows) == len(cases)
        for r in rows:
            assert r["effective_status"] == effective_status(r, today), (dict(r), today)
            seen.add(r["effective_status"])
    assert seen == {"active", "expired", "exhausted", "refunded"}


def test_台北日期換算後SQL函式與Python皆判為已過期(env):
    app, engine, ids = env
    tt = make(client(app, "ops_manager"), ids)
    with engine.begin() as c:
        insert_ticket(c, ids, member_id=member_id(engine), ticket_type_id=tt["id"], end_date=date(2026, 12, 4))
    # UTC 2026-12-04 16:30 = 台北 2026-12-05 00:30
    today = taipei_date(datetime(2026, 12, 4, 16, 30, tzinfo=timezone.utc))
    with engine.connect() as c:
        row = c.execute(text("SELECT * FROM member_ticket_effective(:d)"), {"d": today}).mappings().one()
    assert row["effective_status"] == "expired" == effective_status(row, today)


@pytest.mark.parametrize(
    "over",
    [
        dict(remaining_uses=-1),
        dict(remaining_uses=11),  # 超過總次數
        dict(total_uses=None, remaining_uses=None),  # 計次卡缺次數
        dict(total_uses=10, remaining_uses=None),  # 計次卡缺剩餘次數
        dict(kind="single", total_uses=1, remaining_uses=None),
        dict(total_uses=None, remaining_uses=3),  # 計次卡缺總次數（NULL 不可讓 CHECK 放行）
        dict(kind="single", total_uses=None, remaining_uses=1),  # 單次票缺總次數
        dict(total_uses=0, remaining_uses=0),  # 計次卡總次數為 0
        dict(kind="single", total_uses=1, remaining_uses=2),
        dict(kind="monthly"),  # 月票帶次數
        dict(kind="single", total_uses=2, remaining_uses=1),
        dict(end_date=date(2026, 9, 5)),  # 到期日早於啟用日
        dict(kind="vip"),
        dict(status="expired"),
        dict(amount_payable=-1),
    ],
)
def test_資料庫擋下違規票券(env, over):
    app, engine, ids = env
    tt = make(client(app, "ops_manager"), ids)
    with pytest.raises(IntegrityError):
        with engine.begin() as c:
            insert_ticket(c, ids, member_id=member_id(engine), ticket_type_id=tt["id"], **over)


def test_票種改價次數天數並下架_已售出票券不變(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    tt = make(om, ids)
    with engine.begin() as c:
        tid = insert_ticket(c, ids, member_id=member_id(engine), ticket_type_id=tt["id"])
    sql = text("SELECT total_uses, remaining_uses, start_date, end_date, amount_payable, kind, venue_id "
               "FROM member_ticket WHERE id = :i")
    with engine.connect() as c:
        before = dict(c.execute(sql, {"i": tid}).mappings().one())
    assert om.patch(f"{URL}/{tt['id']}", json={"price": 5000, "uses": 99, "valid_days": 7}).status_code == 200
    assert om.patch(f"{URL}/{tt['id']}", json={"status": "inactive"}).status_code == 200
    with engine.connect() as c:
        after = dict(c.execute(sql, {"i": tid}).mappings().one())
    assert after == before
    assert (before["total_uses"], before["remaining_uses"], before["end_date"], before["amount_payable"]) == (
        10, 3, date(2026, 12, 4), 900)


def test_票種改場地與類型_票券保留購買當下的值(env):
    app, engine, ids = env
    om = client(app, "ops_manager")
    tt = make(om, ids)
    with engine.begin() as c:
        tid = insert_ticket(c, ids, member_id=member_id(engine), ticket_type_id=tt["id"])
    res = om.patch(f"{URL}/{tt['id']}", json={"venue_id": ids["泳池"], "kind": "monthly", "uses": None})
    assert res.status_code == 200, res.text
    with engine.connect() as c:
        row = c.execute(text("SELECT venue_id, kind FROM member_ticket WHERE id = :i"), {"i": tid}).one()
    assert tuple(row) == (ids["健身房"], "punch_card")
