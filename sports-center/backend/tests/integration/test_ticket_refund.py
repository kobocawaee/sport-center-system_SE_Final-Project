"""Story 6.3：會員票券退費（POST /payments/refund、GET /payments/refund-preview?source_type=member_ticket、兩個票券清單的 refundable）。"""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.platform.auth import hash_password
from tests.integration.test_entry_scan import NOW, base, rows, scan
from tests.integration.test_ticket_types import PW, client, env  # noqa: F401  (env 為 fixture)

pytestmark = pytest.mark.integration
REFUND = "/api/v1/payments/refund"
PREVIEW = "/api/v1/payments/refund-preview"
END = date(2026, 12, 5)


def ticket(engine, ids, *, kind="punch_card", total=10, remaining=5, paid=1000, end=END, status="active", pay=True, member_id=None):
    """直接建票並（預設）補上一筆等額付款列；月票次數為 NULL、單次票 total=1（remaining 只能 0 或 1，預設 1）。"""
    if kind == "monthly":
        total = remaining = None
    elif kind == "single":
        total = 1
        remaining = 0 if remaining == 0 else 1
    with engine.begin() as c:
        mid = member_id or c.execute(text("SELECT id FROM member ORDER BY id LIMIT 1")).scalar()
        tid = c.execute(text("SELECT id FROM ticket_type ORDER BY id LIMIT 1")).scalar()
        t = c.execute(
            text(
                "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
                "status,amount_payable,created_at) VALUES (:m,:t,:v,:k,:tot,:r,:s,:e,:st,:p,:now) RETURNING id"
            ),
            {"m": mid, "t": tid, "v": ids["健身房"], "k": kind, "tot": total, "r": remaining,
             "s": end - timedelta(days=30), "e": end, "st": status, "p": paid, "now": NOW},
        ).scalar()
        if pay:
            c.execute(
                text(
                    "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,idempotency_key,created_at) "
                    "VALUES (:m,'member_ticket',:s,:a,'payment','online_sim',:k,now())"
                ),
                {"m": mid, "s": t, "a": paid, "k": f"seed-{t}"},
            )
    return t


def entry(engine, ids, tid, *, left=True):
    with engine.begin() as c:
        mid = c.execute(text("SELECT member_id FROM member_ticket WHERE id=:i"), {"i": tid}).scalar()
        c.execute(
            text("INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at,exit_at) VALUES (:m,:t,:v,:e,:x)"),
            {"m": mid, "t": tid, "v": ids["健身房"], "e": NOW - timedelta(hours=3), "x": NOW - timedelta(hours=2) if left else None},
        )


def refunds(engine, tid):
    return rows(engine, f"SELECT * FROM payment WHERE source_type='member_ticket' AND source_id={tid} AND type='refund'")


def status_of(engine, tid):
    return rows(engine, f"SELECT status FROM member_ticket WHERE id={tid}")[0]["status"]


def other_member(engine):
    with engine.begin() as c:
        return c.execute(
            text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('o','2000-01-02','0922222222','o@x.com',:h) RETURNING id"),
            {"h": hash_password(PW)},
        ).scalar()


def login_other(app):
    c = TestClient(app)
    assert c.post("/api/v1/auth/member/login", json={"email": "o@x.com", "password": PW}).status_code == 200
    return c


def post(c, tid, source_type="member_ticket"):
    return c.post(REFUND, json={"source_type": source_type, "target": tid})


def prev(c, tid, source_type="member_ticket"):
    return c.get(PREVIEW, params={"source_type": source_type, "target": tid})


def code(res):
    return res.json()["error"]["code"]


# ---- AC1～AC3：金額 ----


@pytest.mark.rule("R3")
def test_AC1_計次卡付款1000_總10_剩5_退450_票券refunded(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    res = post(client(app, "member"), t)
    assert res.status_code == 200, res.text
    j = res.json()
    assert (j["source_type"], j["target"], j["refund_amount"]) == ("member_ticket", t, 450)
    (r,) = refunds(engine, t)
    assert r["amount"] == 450 and r["staff_id"] is None and r["idempotency_key"] is None and j["refund_id"] == r["id"]
    assert status_of(engine, t) == "refunded"


def test_AC1_試算與退費同一金額_且回計算方式欄位_不寫資料(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    m = client(app, "member")
    res = prev(m, t)
    assert res.status_code == 200, res.text
    j = res.json()
    assert (j["source_type"], j["paid_amount"], j["refundable_amount"], j["basis"]) == ("member_ticket", 1000, 450, "punch_card")
    assert (j["remaining_uses"], j["total_uses"], float(j["fee_rate"]), j["refund_deadline"]) == (5, 10, 0.1, None)
    assert j["item_name"] == "健身房10次卡"
    assert refunds(engine, t) == [] and status_of(engine, t) == "active"
    assert post(m, t).json()["refund_amount"] == j["refundable_amount"]


@pytest.mark.rule("R3")
def test_AC2_付款999_總7_剩3_退385(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, total=7, remaining=3, paid=999)
    assert post(client(app, "member"), t).json()["refund_amount"] == 385


@pytest.mark.rule("R3")
def test_手續費比例取自規則參數_不寫死(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    m = client(app, "member")
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value='0.20' WHERE param_key='punch_card_fee_rate'"))
    try:
        j = prev(m, t).json()
        assert (j["refundable_amount"], float(j["fee_rate"])) == (400, 0.2)  # 1000 × 5 ÷ 10 × 0.8
        assert post(m, t).json()["refund_amount"] == 400
    finally:
        with engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='0.10' WHERE param_key='punch_card_fee_rate'"))


@pytest.mark.parametrize("kind", ["single", "monthly"])
@pytest.mark.rule("R13")
def test_AC3_未入場的單次票或月票_全額退(env, kind):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, kind=kind, paid=300)
    m = client(app, "member")
    j = prev(m, t).json()
    assert (j["basis"], j["refundable_amount"], j["remaining_uses"], j["fee_rate"]) == ("full", 300, None, None)
    assert post(m, t).json()["refund_amount"] == 300
    assert status_of(engine, t) == "refunded"


def test_金額為0_不寫退款列_票券作廢(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, total=3, remaining=1, paid=1)  # 1 × 1 ÷ 3 × 0.9 = 0.3 → 0
    m = client(app, "member")
    assert prev(m, t).json()["refundable_amount"] == 0
    j = post(m, t).json()
    assert (j["refund_id"], j["refund_amount"]) == (None, 0)
    assert refunds(engine, t) == [] and status_of(engine, t) == "refunded"


# ---- AC4、AC5、AC11：不可退 ----


@pytest.mark.rule("R13")
def test_AC4_已入場過的月票_TICKET_USED_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, kind="monthly")
    entry(engine, ids, t)
    m = client(app, "member")
    for res in (post(m, t), prev(m, t)):
        assert (res.status_code, code(res)) == (422, "TICKET_USED_NOT_REFUNDABLE")
    assert refunds(engine, t) == [] and status_of(engine, t) == "active"


@pytest.mark.rule("R13")
def test_AC5_已過期_次數用完含已入場單次票_已退費_TICKET_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    expired = ticket(engine, ids, end=date(2026, 11, 4))
    exhausted = ticket(engine, ids, remaining=0)
    single_used = ticket(engine, ids, kind="single", remaining=0)
    entry(engine, ids, single_used)
    refunded = ticket(engine, ids, status="refunded")
    m = client(app, "member")
    for t in (expired, exhausted, single_used, refunded):
        for res in (post(m, t), prev(m, t)):
            assert (res.status_code, code(res)) == (422, "TICKET_NOT_REFUNDABLE"), t
        assert refunds(engine, t) == []


def test_AC11_在場中的計次卡_TICKET_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    entry(engine, ids, t, left=False)
    m = client(app, "member")
    for res in (post(m, t), prev(m, t)):
        assert (res.status_code, code(res)) == (422, "TICKET_NOT_REFUNDABLE")
    assert refunds(engine, t) == [] and status_of(engine, t) == "active"


def test_AC11_在場中的單次票_TICKET_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, kind="single", remaining=0)  # 入場已扣掉唯一一次，人還在場內（exit_at 為 NULL）
    entry(engine, ids, t, left=False)
    for c in (client(app, "member"), fd):
        for res in (post(c, t), prev(c, t)):
            assert (res.status_code, code(res)) == (422, "TICKET_NOT_REFUNDABLE")
    assert refunds(engine, t) == [] and status_of(engine, t) == "active"


@pytest.mark.rule("R13")
def test_AC11_在場中的月票_TICKET_USED_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, kind="monthly")
    entry(engine, ids, t, left=False)
    m = client(app, "member")
    for res in (post(m, t), prev(m, t)):
        assert (res.status_code, code(res)) == (422, "TICKET_USED_NOT_REFUNDABLE")
    assert refunds(engine, t) == []


@pytest.mark.rule("R3")
def test_計次卡入場並離場後_可退_依離場後剩餘次數(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, remaining=4)
    entry(engine, ids, t)
    assert post(client(app, "member"), t).json()["refund_amount"] == 360  # 1000 × 4 ÷ 10 × 0.9


# ---- AC6：退費後入場 ----


def test_AC6_退費後刷卡入場被拒_票券refunded(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, remaining=5)
    assert post(client(app, "member"), t).status_code == 200
    res = scan(fd, ids["健身房"], no)
    assert (res.status_code, code(res)) == (422, "NO_VALID_TICKET")
    assert status_of(engine, t) == "refunded" and rows(engine, "SELECT * FROM entry") == []


# ---- AC7：重送 ----


def test_AC7_連續送出兩次_只有第一次成功_第二次TICKET_NOT_REFUNDABLE(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    m = client(app, "member")
    assert post(m, t).status_code == 200
    res = post(m, t)
    assert (res.status_code, code(res)) == (422, "TICKET_NOT_REFUNDABLE")
    assert len(refunds(engine, t)) == 1


# ---- AC8：員工代辦 ----


def test_AC8_員工代辦_退款列staff_id為該員工(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    res = post(fd, t)
    assert res.status_code == 200, res.text
    staff_id = rows(engine, "SELECT id FROM staff WHERE username='front_desk'")[0]["id"]
    (r,) = refunds(engine, t)
    assert r["staff_id"] == staff_id and r["amount"] == 450
    assert prev(fd, ticket(engine, ids)).status_code == 200  # 員工可試算任何會員的票


def test_AC8_員工id不等於票券會員id時仍可代辦_本人檢查只對會員(env):
    """員工與會員是兩個 id 空間：只有會員才比對本人。若連員工也比 id，員工 id 恰與會員 id 相同時才會通過，其餘 404。"""
    app, engine, ids, no, fd = base(env)
    staff_id = rows(engine, "SELECT id FROM staff WHERE username='front_desk'")[0]["id"]
    bid = other_member(engine)
    assert bid != staff_id, "測試前提：員工 id 須不同於該會員 id"
    t = ticket(engine, ids, member_id=bid)
    assert prev(fd, t).status_code == 200
    res = post(fd, t)
    assert res.status_code == 200, res.text
    assert refunds(engine, t)[0]["staff_id"] == staff_id


# ---- AC9：權限 ----


def test_AC9_會員A對會員B的票_退費與試算一律404_含不可退狀態(env):
    app, engine, ids, no, fd = base(env)
    bid = other_member(engine)
    b = login_other(app)
    mine = ticket(engine, ids)
    for t in (mine, ticket(engine, ids, status="refunded"), ticket(engine, ids, kind="monthly"), ticket(engine, ids, end=date(2026, 11, 1))):
        for res in (post(b, t), prev(b, t)):
            assert (res.status_code, code(res)) == (404, "NOT_FOUND"), t
    in_field = ticket(engine, ids)
    entry(engine, ids, in_field, left=False)
    assert code(post(b, in_field)) == "NOT_FOUND" and code(prev(b, in_field)) == "NOT_FOUND"
    assert refunds(engine, mine) == [] and status_of(engine, mine) == "active"
    assert post(b, 999999).status_code == 404 and prev(b, 999999).status_code == 404  # 不存在同為 404
    own = ticket(engine, ids, member_id=bid)  # B 自己的票可退
    assert post(b, own).status_code == 200


@pytest.mark.parametrize("role", ["coach", "ops_manager", "sys_admin"])
def test_AC9_教練_營運主管_系統管理員_403(env, role):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    c = client(app, role)
    for res in (post(c, t), prev(c, t)):
        assert (res.status_code, code(res)) == (403, "FORBIDDEN")
    assert refunds(engine, t) == []


def test_AC9_訪客401(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    g = client(app, "guest")
    for res in (post(g, t), prev(g, t)):
        assert (res.status_code, code(res)) == (401, "UNAUTHENTICATED")


def test_來源類型分流_POST只收member_ticket_其他400_無權者先403(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    m = client(app, "member")
    for c in (m, fd):
        for st in ("reservation", "enrollment"):
            res = post(c, t, st)
            assert (res.status_code, code(res)) == (400, "VALIDATION_ERROR"), st
    coach = client(app, "coach")
    assert code(post(coach, t, "reservation")) == "FORBIDDEN"  # 無權者仍先 403
    assert code(prev(coach, t, "enrollment")) == "FORBIDDEN"
    res = prev(m, t, "enrollment")
    assert (res.status_code, code(res)) == (400, "VALIDATION_ERROR")
    assert refunds(engine, t) == []


# ---- AC10：帳本 ----


def test_AC10_退費後退款合計不超過付款合計(env):
    app, engine, ids, no, fd = base(env)
    for kind, paid in (("punch_card", 1000), ("single", 150), ("monthly", 1500)):
        t = ticket(engine, ids, paid=paid, kind=kind)
        assert post(client(app, "member"), t).status_code == 200
        (tot,) = rows(
            engine,
            "SELECT coalesce(sum(amount) FILTER (WHERE type='refund'),0) AS r, coalesce(sum(amount) FILTER (WHERE type='payment'),0) AS p "
            f"FROM payment WHERE source_type='member_ticket' AND source_id={t}",
        )
        assert 0 < tot["r"] <= tot["p"] == paid


def test_無付款列的票券_退費整筆回滾_票券維持有效(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids, pay=False)
    res = post(client(app, "member"), t)
    assert (res.status_code, code(res)) == (422, "NO_PAYMENT_TO_REFUND")
    assert status_of(engine, t) == "active" and refunds(engine, t) == []


# ---- 兩個票券清單的 refundable ----


def test_兩個清單的refundable_與退費判斷一致(env):
    app, engine, ids, no, fd = base(env)
    ok = ticket(engine, ids)
    single_ok = ticket(engine, ids, kind="single", paid=150)
    expired = ticket(engine, ids, end=date(2026, 11, 4))
    refunded = ticket(engine, ids, status="refunded")
    in_field = ticket(engine, ids, remaining=4)
    entry(engine, ids, in_field, left=False)
    used_monthly = ticket(engine, ids, kind="monthly")
    entry(engine, ids, used_monthly)
    fresh_monthly = ticket(engine, ids, kind="monthly")
    expect = {ok: True, single_ok: True, expired: False, refunded: False, in_field: False, used_monthly: False, fresh_monthly: True}
    m = client(app, "member")
    mine = {r["id"]: r for r in m.get("/api/v1/member-tickets/me").json()}
    assert {i: mine[i]["refundable"] for i in expect} == expect
    counter = {r["id"]: r["refundable"] for r in fd.get(f"/api/v1/counter/members/{no}/tickets").json()}
    assert counter == {i: v for i, v in expect.items() if i in (ok, single_ok, in_field, used_monthly, fresh_monthly)}  # 只列有效票
    for i, want in expect.items():  # 與實際試算的判斷一致
        assert (prev(m, i).status_code == 200) == want, i
    assert set(mine[ok]) == {
        "id", "ticket_name", "kind", "venue_id", "venue_name", "total_uses", "remaining_uses",
        "start_date", "end_date", "effective_status", "refundable",
    }


def test_退費後清單即時反映_refunded且不可再退(env):
    app, engine, ids, no, fd = base(env)
    t = ticket(engine, ids)
    m = client(app, "member")
    assert post(m, t).status_code == 200
    (row,) = [r for r in m.get("/api/v1/member-tickets/me").json() if r["id"] == t]
    assert (row["effective_status"], row["refundable"]) == ("refunded", False)
    assert fd.get(f"/api/v1/counter/members/{no}/tickets").json() == []
