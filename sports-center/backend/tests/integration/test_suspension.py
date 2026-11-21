"""Story 7.2：點數、自動停權與停權檢查（AC1～AC7、D1 邊界、D3 通知、D4「仍可執行」、檢查順序）。

AC8（並行）在 tests/concurrency/test_suspension_race.py。
點數用時間點算（created_at 大於最近一次停權的 created_at），故每次記點的 now 要嚴格遞增。
"""
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.compliance import public as compliance
from app.modules.identity.notification_service import NotificationService
from app.platform.clock import FixedClock
from app.platform.notify import register_notifier
from app.platform.uow import UnitOfWork
from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    NOW, at, book, client, code, env, mid, rows, seed_reservation,
)

pytestmark = pytest.mark.integration
PAY = "/api/v1/payments"
DAY = "2026-11-06"


@pytest.fixture(autouse=True)
def _notifier():
    register_notifier(NotificationService())


def rec(engine, m, sid, now):
    """以 `now` 為交易時間記 1 點，回傳違規 id。"""
    with Session(engine) as session, session.begin():
        uow = UnitOfWork(session, now)
        vid = compliance.record_violation(uow, m, "reservation", sid, "no_show", now, "羽球場A", now)
    assert vid is not None
    return vid


def minutes(n):
    return NOW + timedelta(minutes=n)


def suspend(engine, m):
    """記滿 3 點觸發停權（NOW、+1、+2 分）；停權 created_at＝NOW+2 分。"""
    for i in range(3):
        rec(engine, m, 100 + i, minutes(i))


def suspensions(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text("SELECT * FROM suspension ORDER BY id")).mappings()]


def notes(engine, event=None):
    sql = "SELECT event_type, content FROM notification" + (" WHERE event_type=:e" if event else "") + " ORDER BY id"
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(sql), {"e": event}).mappings()]


def pts(engine, m, now=None):
    with Session(engine) as session, session.begin():
        return compliance.points(UnitOfWork(session, now or minutes(60)), m)


def set_param(engine, key, value):
    with engine.begin() as c:
        c.execute(text("UPDATE rule_parameter SET param_value=:v WHERE param_key=:k"), {"v": value, "k": key})


@pytest.mark.rule("R7")
def test_AC1_第三點建立停權_起訖日與通知_點數歸零(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    rec(engine, m, 100, minutes(0))
    rec(engine, m, 101, minutes(1))
    assert suspensions(engine) == []
    rec(engine, m, 102, minutes(2))
    (s,) = suspensions(engine)
    # 起日＝今天（台北 11/05），迄日＝今天＋30−1＝12/04（含當天）
    assert (str(s["start_date"]), str(s["end_date"]), s["cancelled"], s["member_id"]) == ("2026-11-05", "2026-12-04", False, m)
    (n,) = notes(engine, "suspension_started")
    assert "2026/12/04" in n["content"]
    assert pts(engine, m) == 0  # 停權後點數歸零


@pytest.mark.rule("R7")
def test_D1_觸發停權的那一筆不算在停權後的點數裡(env):
    """用 created_at「大於」而非 start_date／「大於等於」：停權一開始就是 0 點，之後的第一筆才是 1 點。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    assert pts(engine, m, minutes(2)) == 0  # 觸發的違規 id 等於 trigger_violation_id，不計入
    rec(engine, m, 200, minutes(3))
    assert pts(engine, m, minutes(3)) == 1
    rec(engine, m, 201, minutes(4))
    assert pts(engine, m, minutes(4)) == 2


def test_D1_沒有停權過計全部_撤銷的不計(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    assert pts(engine, m) == 0
    rec(engine, m, 100, minutes(0))
    vid = rec(engine, m, 101, minutes(1))
    assert pts(engine, m) == 2
    with engine.begin() as c:
        sid = c.execute(text("SELECT id FROM staff LIMIT 1")).scalar_one()
        c.execute(
            text("UPDATE violation SET revoked=true, revoke_reason='申訴成立', revoked_by=:s, revoked_at=now() WHERE id=:v"),
            {"s": sid, "v": vid},
        )
    assert pts(engine, m) == 1


def test_D1_已取消的停權不當作歸零基準(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    with engine.begin() as c:
        c.execute(text("UPDATE suspension SET cancelled=true"))
    assert pts(engine, m) == 3  # 取消後回到計全部
    with Session(engine) as session, session.begin():
        assert compliance.active_suspension(UnitOfWork(session, minutes(3)), m, minutes(3).date()) is None


def test_D3_通知_total_points_觸發停權那則仍是3_接著發suspension_started(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    ns = notes(engine)
    assert [n["event_type"] for n in ns] == ["violation_recorded"] * 3 + ["suspension_started"]
    assert [("累計 %d 點" % i) in ns[i - 1]["content"] for i in (1, 2, 3)] == [True, True, True]
    rec(engine, m, 200, minutes(3))  # 停權後的第一筆：只算停權後的
    assert "累計 1 點" in notes(engine, "violation_recorded")[-1]["content"]


@pytest.mark.rule("R7")
def test_AC2_停權中預約_422_SUSPENDED_含結束日_無新列(env):
    app, engine = env
    suspend(engine, mid(engine, "m@x.com"))
    res = book(app, engine, day=DAY)
    assert res.status_code == 422 and code(res) == "SUSPENDED"
    assert res.json()["error"]["details"] == {"end_date": "2026-12-04"}
    assert rows(engine) == 0
    assert book(app, engine, who="o@x.com", day=DAY).status_code == 201  # 別人不受影響


def _booked_and_paid(app, engine, day="2026-11-08"):
    """走真實流程建立並付款，取得「已確認且有付款紀錄」的預約 id（取消才有款可退）。"""
    res = book(app, engine, day=day)
    assert res.status_code == 201, res.text
    rid = res.json()["id"]
    paid = client(app, "m@x.com").post(
        PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": "K0"}
    )
    assert paid.status_code == 200, paid.text
    return rid


def test_AC3_停權中仍可取消既有預約(env):
    app, engine = env
    rid = _booked_and_paid(app, engine)
    suspend(engine, mid(engine, "m@x.com"))
    res = client(app, "m@x.com").post(f"/api/v1/reservations/{rid}/cancel")
    assert res.status_code == 200, res.text
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM reservation")).scalar_one() == "cancelled"


@pytest.mark.rule("R7")
def test_AC4_停權中再記點_違規與通知照常_不延長不新增(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    before = suspensions(engine)
    for i in range(3):  # 停權後再 3 點（點數 ≥ 門檻）：拿掉「目前是否停權中」的判斷就會再開一筆
        rec(engine, m, 200 + i, minutes(3 + i))
    assert suspensions(engine) == before
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM violation")).scalar_one() == 6
    assert len(notes(engine, "violation_recorded")) == 6 and len(notes(engine, "suspension_started")) == 1


@pytest.mark.rule("R7")
def test_AC5_結束日當天仍停權_隔天自動解除_再達門檻開新停權(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    suspend(engine, m)
    app.state.clock = FixedClock(at("2026-12-04", 10))  # 結束日當天
    res = book(app, engine, day="2026-12-05")
    assert res.status_code == 422 and code(res) == "SUSPENDED"
    app.state.clock = FixedClock(at("2026-12-05", 10))  # 結束日隔天，不靠排程
    assert book(app, engine, day="2026-12-06").status_code == 201
    base = at("2026-12-05", 10)
    rec(engine, m, 300, base)
    rec(engine, m, 301, base + timedelta(minutes=1))
    assert len(suspensions(engine)) == 1
    rec(engine, m, 302, base + timedelta(minutes=2))
    new = suspensions(engine)[1]
    assert (str(new["start_date"]), str(new["end_date"])) == ("2026-12-05", "2027-01-03")


def test_AC6_停權前已確認的預約維持有效(env):
    app, engine = env
    rid = _booked_and_paid(app, engine)
    suspend(engine, mid(engine, "m@x.com"))
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one() == "confirmed"


@pytest.mark.rule("R7")
def test_AC7_門檻改為2點即停權_程式不改(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    set_param(engine, "suspension_threshold", "2")
    try:
        rec(engine, m, 100, minutes(0))
        assert suspensions(engine) == []
        rec(engine, m, 101, minutes(1))
        assert len(suspensions(engine)) == 1
    finally:
        set_param(engine, "suspension_threshold", "3")


@pytest.mark.rule("R7")
def test_停權天數來自規則參數_不寫死(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    set_param(engine, "suspension_days", "10")
    try:
        suspend(engine, m)
        (s,) = suspensions(engine)
        assert str(s["end_date"]) == "2026-11-14"  # 11/05＋10−1
    finally:
        set_param(engine, "suspension_days", "30")


def test_停權日期以台北日期計(env):
    """UTC 還在 11/04、台北已是 11/05 的時間點記點：起日為台北日期。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    base = at("2026-11-05", 1)  # 台北 01:00 ＝ UTC 11/04 17:00
    for i in range(3):
        rec(engine, m, 100 + i, base + timedelta(minutes=i))
    assert str(suspensions(engine)[0]["start_date"]) == "2026-11-05"


# ---- D4：停權中仍可執行 ----

@pytest.mark.rule("R7")
def test_D4_停權中仍可點交停權前已確認的預約(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    seed_reservation(engine, "m@x.com", "羽球場A", "2026-11-05", 10)  # 點交窗 09:45–10:15，NOW 10:00
    suspend(engine, m)
    with engine.connect() as c:
        rid = c.execute(text("SELECT id FROM reservation")).scalar_one()
    res = client(app, "front_desk").post(f"/api/v1/reservations/{rid}/check-in")
    assert res.status_code == 200, res.text
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM reservation")).scalar_one() == "in_use"


def test_D4_停權中仍可付款停權前建立的待繳費預約(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 14, status="pending_payment", deadline=at(DAY, 12))
    suspend(engine, m)
    with engine.connect() as c:
        rid = c.execute(text("SELECT id FROM reservation")).scalar_one()
    res = client(app, "m@x.com").post(
        PAY, json={"source_type": "reservation", "target": rid, "outcome": "success"}, headers={"Idempotency-Key": "K1"}
    )
    assert res.status_code == 200, res.text
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM reservation")).scalar_one() == "confirmed"


def test_D4_停權中仍可讀站內通知_且看得到suspension_started(env):
    app, engine = env
    suspend(engine, mid(engine, "m@x.com"))
    res = client(app, "m@x.com").get("/api/v1/notifications/me")
    assert res.status_code == 200, res.text
    assert "suspension_started" in [n["event_type"] for n in res.json()]


# ---- ③ 的位置：多個條件同時不符合時回哪一個錯誤 ----

@pytest.mark.parametrize(
    "kw,expected",
    [
        ({"venue": "維修場"}, "VENUE_CLOSED"),  # ① 在 ③ 前
        ({"venue": "健身房"}, "VENUE_NOT_RESERVABLE"),  # ①
        ({"minute": 30}, "INVALID_SLOT"),  # ② 在 ③ 前
        ({"hour": 6}, "OUTSIDE_OPENING_HOURS"),  # ②
        ({"day": "2026-11-30"}, "SUSPENDED"),  # ④ 窗口外：③ 在 ④ 前
        ({"day": "2026-11-05", "hour": 9}, "SUSPENDED"),  # ⑤ 已開始
        ({"hour": 14, "hours": 3}, "SUSPENDED"),  # ⑦ 超過每日上限
    ],
)
def test_檢查順序_停權在2之後_4之前(env, kw, expected):
    app, engine = env
    suspend(engine, mid(engine, "m@x.com"))
    kw = {"day": DAY, **kw}
    res = book(app, engine, **kw)
    assert res.status_code == 422 and code(res) == expected, res.text
    assert rows(engine) == 0


def test_未停權時各錯誤仍回原本的錯誤碼(env):
    """拆成兩段後 ④⑤ 的行為不變。"""
    app, engine = env
    assert code(book(app, engine, day="2026-11-30")) == "OUT_OF_WINDOW"
    assert code(book(app, engine, day="2026-11-05", hour=9)) == "SLOT_IN_PAST"


def test_違規時間必須等於交易時間_否則拋錯且不寫入(env):
    """P1：now ≠ uow.now 會讓點數歸零靜默算錯，要在寫入前就擋下。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    with Session(engine) as session, session.begin():
        uow = UnitOfWork(session, NOW)
        with pytest.raises(ValueError, match="違規時間必須與交易時間相同"):
            compliance.record_violation(uow, m, "reservation", 900, "no_show", NOW + timedelta(minutes=1), "羽球場A", NOW)
    with Session(engine) as session:
        n = session.execute(text("SELECT count(*) FROM violation WHERE member_id = :m"), {"m": m}).scalar_one()
    assert n == 0
