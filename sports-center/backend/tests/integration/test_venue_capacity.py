"""Story 5.6：在場人數上限（R4／R14）。容量取自 venue.capacity；人數只由 occupancy() 現算。"""
from datetime import date

import pytest
from sqlalchemy import text

from app.modules.access import service as access
from app.platform.uow import open_uow
from tests.integration.test_entry_scan import NOW, base, give, jump, leave, remaining, rows, scan
from tests.integration.test_ticket_types import env  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration


def set_capacity(engine, ids, venue, n):
    with engine.begin() as c:
        c.execute(text("UPDATE venue SET capacity = :n WHERE id = :v"), {"n": n, "v": ids[venue]})


def new_member(engine, ids, venue, i, *, inside=False, with_ticket=True) -> str:
    """建一位額外會員；可附月票、可直接插入一筆未離場的入場紀錄（不經 API）。"""
    with engine.begin() as c:
        mid = c.execute(
            text(
                "INSERT INTO member(name,birth_date,phone,email,password_hash) "
                "VALUES (:n,'2000-01-02',:p,:e,'x') RETURNING id"
            ),
            {"n": f"f{i}", "p": f"09{i:08d}", "e": f"f{i}@x.com"},
        ).scalar()
        no = c.execute(text("SELECT member_no FROM member WHERE id=:i"), {"i": mid}).scalar()
        if not with_ticket:
            return no
        tid = c.execute(text("SELECT id FROM ticket_type ORDER BY id LIMIT 1")).scalar()
        mt = c.execute(
            text(
                "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
                "status,amount_payable,created_at) VALUES (:m,:t,:v,'monthly',NULL,NULL,:s,:e,'active',100,:now) RETURNING id"
            ),
            {"m": mid, "t": tid, "v": ids[venue], "s": date(2026, 10, 1), "e": date(2026, 12, 31), "now": NOW},
        ).scalar()
        if inside:
            c.execute(
                text("INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at) VALUES (:m,:t,:v,:at)"),
                {"m": mid, "t": mt, "v": ids[venue], "at": NOW},
            )
    return no


def fill(engine, ids, venue, n, start=100):
    for i in range(n):
        new_member(engine, ids, venue, start + i, inside=True)


def occupancy(app, engine, ids, venue):
    with open_uow(engine, app.state.clock) as uow:
        return access.occupancy(uow, ids[venue])


@pytest.mark.rule("R4")
def test_差一人時最後一位成功_回報入場後人數與容量(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 3)
    fill(engine, ids, "健身房", 2)
    give(engine, ids, remaining=3)
    res = scan(fd, ids["健身房"], no)
    assert res.status_code == 201, res.text
    assert (res.json()["occupancy"], res.json()["capacity"]) == (3, 3)
    assert occupancy(app, engine, ids, "健身房") == 3


@pytest.mark.rule("R4")
def test_已滿_VENUE_FULL_details_不扣次_不建entry(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 3)
    fill(engine, ids, "健身房", 3)
    give(engine, ids, remaining=3)
    res = scan(fd, ids["健身房"], no)
    err = res.json()["error"]
    assert (res.status_code, err["code"], err["details"]) == (409, "VENUE_FULL", {"current": 3, "capacity": 3})
    assert [r for r in remaining(engine) if r is not None] == [3]  # 填充會員的月票為 NULL，只看本人的計次卡
    assert len(rows(engine, "SELECT * FROM entry")) == 3


@pytest.mark.rule("R14")
def test_R14_各場地依自己的容量_健身房滿不影響泳池(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 2)
    set_capacity(engine, ids, "泳池", 3)
    fill(engine, ids, "健身房", 2)
    fill(engine, ids, "泳池", 1, start=200)
    give(engine, ids, venue="泳池", remaining=3)
    res = scan(fd, ids["泳池"], no)
    assert (res.status_code, res.json()["occupancy"], res.json()["capacity"]) == (201, 2, 3)
    # 泳池補滿後同樣被拒（健身房仍是自己的 2／2）
    fill(engine, ids, "泳池", 1, start=300)
    other = new_member(engine, ids, "泳池", 400)
    res = scan(fd, ids["泳池"], other)
    assert (res.status_code, res.json()["error"]["details"]) == (409, {"current": 3, "capacity": 3})


@pytest.mark.rule("R4")
def test_容量改大後可再入場_不寫死容量(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 2)
    fill(engine, ids, "健身房", 2)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], no).status_code == 409
    set_capacity(engine, ids, "健身房", 3)
    assert scan(fd, ids["健身房"], no).status_code == 201


@pytest.mark.rule("R4")
def test_容量被調低到少於在場人數_仍拒絕且details照實回報(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 3)
    fill(engine, ids, "健身房", 3)
    set_capacity(engine, ids, "健身房", 2)  # 營運調低容量，在場 3 人 > 容量 2
    give(engine, ids, remaining=3)
    res = scan(fd, ids["健身房"], no)
    err = res.json()["error"]
    assert (res.status_code, err["code"], err["details"]) == (409, "VENUE_FULL", {"current": 3, "capacity": 2})
    assert [r for r in remaining(engine) if r is not None] == [3]
    assert len(rows(engine, "SELECT * FROM entry")) == 3


@pytest.mark.rule("R4")
def test_有人離場就釋出名額_occupancy只算未離場(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 2)
    fill(engine, ids, "健身房", 2)
    give(engine, ids, remaining=3)
    assert occupancy(app, engine, ids, "健身房") == 2
    assert scan(fd, ids["健身房"], no).status_code == 409
    with engine.begin() as c:
        c.execute(text("UPDATE entry SET exit_at = entry_at WHERE id = (SELECT min(id) FROM entry)"))
    assert occupancy(app, engine, ids, "健身房") == 1
    assert scan(fd, ids["健身房"], no).status_code == 201
    assert occupancy(app, engine, ids, "健身房") == 2


def test_檢查順序_已在場內先於容量_容量先於票券(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 2)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], no).status_code == 201  # 本人已在場（1／2）
    fill(engine, ids, "健身房", 1)  # 補滿（2／2）
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (409, "ALREADY_INSIDE")  # 已在場內先於容量
    other = new_member(engine, ids, "健身房", 50, with_ticket=False)  # 滿場且沒有票
    res = scan(fd, ids["健身房"], other)
    assert (res.status_code, res.json()["error"]["code"]) == (409, "VENUE_FULL")  # 容量先於票券


def test_開放時間外先回VENUE_CLOSED_不看容量(env):
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 1)
    fill(engine, ids, "健身房", 1)
    give(engine, ids, remaining=3)
    fd = jump(app, NOW.replace(hour=23))
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, res.json()["error"]["code"]) == (422, "VENUE_CLOSED")


@pytest.mark.rule("R4")
def test_滿場拒絕後釋出名額即可入場(env):
    """VENUE_FULL 整筆回滾，venue 列鎖隨交易釋放；之後有人離場即可入場。"""
    app, engine, ids, no, fd = base(env)
    set_capacity(engine, ids, "健身房", 1)
    fill(engine, ids, "健身房", 1)
    give(engine, ids, remaining=3)
    assert scan(fd, ids["健身房"], no).status_code == 409
    leave(engine)
    assert scan(fd, ids["健身房"], no).status_code == 201
