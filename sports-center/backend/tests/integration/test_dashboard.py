"""Story 9.1：營運儀表板 `GET /api/v1/dashboard/{occupancy,utilization,fill-rate,revenue}`。

測試資料直接 INSERT（資料庫 CHECK 仍生效）；時鐘固定在 2026-11-05（週四）10:00 +08:00。
AC 對應：1 在場人數、2 使用率、3 滿班率、4 營收、5 預設本月、6 與明細逐筆加總比對（權限 AC 7 見 test_permission_matrix.py）。
"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
PW = "Abc12345"
TZ = ZoneInfo("Asia/Taipei")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=TZ)
BASE = "/api/v1/dashboard"
ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]


def at(month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=TZ)


class Env:
    def __init__(self, app, engine):
        self.app, self.engine = app, engine
        self.seq = iter(range(1, 100_000))
        with engine.begin() as c:
            h = hash_password(PW)
            for r in ROLES:
                c.execute(
                    text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:r,:r,'0900000000',:r,:h)"),
                    {"r": r, "h": h},
                )
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('m','2000-01-02','0911111111','m@x.com',:h)"),
                {"h": h},
            )
            self.coach = c.execute(text("SELECT id FROM staff WHERE username='coach'")).scalar_one()
            self.member0 = c.execute(text("SELECT id FROM member WHERE email='m@x.com'")).scalar_one()
            self.ticket_type = None

    # ---- 登入 ----
    def client(self, who: str) -> TestClient:
        c = TestClient(self.app)
        if who == "guest":
            return c
        if who == "member":
            assert c.post("/api/v1/auth/member/login", json={"email": "m@x.com", "password": PW}).status_code == 200
        else:
            assert c.post("/api/v1/auth/staff/login", json={"username": who, "password": PW}).status_code == 200
        return c

    def om(self) -> TestClient:
        return self.client("ops_manager")

    # ---- 資料 ----
    def venue(self, name, mode, *, capacity=10, open_="08:00", close="22:00", status="open") -> int:
        with self.engine.begin() as c:
            return c.execute(
                text(
                    "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                    "VALUES (:n,:n,:m,:cap,:o,:c,:s,now()) RETURNING id"
                ),
                {"n": name, "m": mode, "cap": capacity, "o": open_, "c": close, "s": status},
            ).scalar_one()

    def members(self, n: int) -> list[int]:
        out = []
        with self.engine.begin() as c:
            for _ in range(n):
                i = next(self.seq)
                out.append(
                    c.execute(
                        text(
                            "INSERT INTO member(name,birth_date,phone,email,password_hash) "
                            "VALUES (:n,'2000-01-02','0911111111',:e,'x') RETURNING id"
                        ),
                        {"n": f"會員{i}", "e": f"u{i}@x.com"},
                    ).scalar_one()
                )
        return out

    def reservation(self, venue_id, start: datetime, hours: float, status, member_id=None) -> int:
        end = start + timedelta(hours=hours)
        with self.engine.begin() as c:
            return c.execute(
                text(
                    "INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,"
                    "cancel_reason,created_at) VALUES (:m,:v,:d,:s,:e,:st,100,:dl,:cr,:now) RETURNING id"
                ),
                {
                    "m": member_id or self.member0, "v": venue_id, "d": start.date(), "s": start, "e": end, "st": status,
                    "dl": NOW + timedelta(hours=1) if status == "pending_payment" else None,
                    "cr": "member_cancelled" if status == "cancelled" else None, "now": NOW,
                },
            ).scalar_one()

    def _ticket(self, c, member_id, venue_id) -> int:
        if self.ticket_type is None:
            vid = c.execute(text("SELECT id FROM venue ORDER BY id LIMIT 1")).scalar_one()
            self.ticket_type = c.execute(
                text(
                    "INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
                    "VALUES ('月票',:v,'monthly',NULL,30,100,'active',now()) RETURNING id"
                ),
                {"v": vid},
            ).scalar_one()
        return c.execute(
            text(
                "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,"
                "status,amount_payable,created_at) VALUES (:m,:t,:v,'monthly',NULL,NULL,'2026-10-01','2026-12-31','active',100,:now) "
                "RETURNING id"
            ),
            {"m": member_id, "t": self.ticket_type, "v": venue_id, "now": NOW},
        ).scalar_one()

    def entry(self, venue_id, member_id, entry_at: datetime, exit_at: datetime | None) -> int:
        with self.engine.begin() as c:
            tid = self._ticket(c, member_id, venue_id)
            return c.execute(
                text(
                    "INSERT INTO entry(member_id,member_ticket_id,venue_id,entry_at,exit_at) "
                    "VALUES (:m,:t,:v,:a,:b) RETURNING id"
                ),
                {"m": member_id, "t": tid, "v": venue_id, "a": entry_at, "b": exit_at},
            ).scalar_one()

    def course(self, name, seat_limit, classroom_id) -> int:
        with self.engine.begin() as c:
            return c.execute(
                text(
                    "INSERT INTO course(name,coach_id,classroom_id,seat_limit,price,status,created_at) "
                    "VALUES (:n,:co,:r,:s,500,'active',now()) RETURNING id"
                ),
                {"n": name, "co": self.coach, "r": classroom_id, "s": seat_limit},
            ).scalar_one()

    def session(self, course_id, classroom_id, start: datetime, status="open") -> int:
        with self.engine.begin() as c:
            return c.execute(
                text(
                    "INSERT INTO course_session(course_id,classroom_id,coach_id,session_date,start_at,end_at,status,created_at) "
                    "VALUES (:c,:r,:co,:d,:s,:e,:st,now()) RETURNING id"
                ),
                {"c": course_id, "r": classroom_id, "co": self.coach, "d": start.date(), "s": start,
                 "e": start + timedelta(hours=1), "st": status},
            ).scalar_one()

    def enroll(self, session_id, statuses: dict[str, int]) -> None:
        """依狀態各建 n 筆報名（每筆用新會員，避開「同會員同場次只能一筆有效報名」）。"""
        for status, n in statuses.items():
            for member_id in self.members(n):
                with self.engine.begin() as c:
                    c.execute(
                        text(
                            "INSERT INTO enrollment(member_id,session_id,status,enrolled_at,amount_payable,payment_deadline) "
                            "VALUES (:m,:s,:st,:now,500,:dl)"
                        ),
                        {"m": member_id, "s": session_id, "st": status, "now": NOW,
                         "dl": NOW + timedelta(hours=1) if status == "pending_payment" else None},
                    )

    def pay(self, source_type, amount, when: datetime, kind="payment") -> None:
        n = next(self.seq)
        with self.engine.begin() as c:
            c.execute(
                text(
                    "INSERT INTO payment(member_id,source_type,source_id,amount,type,method,staff_id,idempotency_key,created_at) "
                    "VALUES (:m,:st,:sid,:a,:t,'online_sim',NULL,:k,:at)"
                ),
                {"m": self.member0, "st": source_type, "sid": n, "a": amount, "t": kind,
                 "k": f"k{n}" if kind == "payment" else None, "at": when},
            )


@pytest.fixture
def env(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    app = create_app(Settings(app_env="test", database_url=test_database_url))
    app.state.clock = FixedClock(NOW)  # 先固定時鐘再登入，避免工作階段與時鐘錯位
    yield Env(app, migrated_engine)
    truncate_business_tables(migrated_engine)


def get(env, path, **params):
    res = env.om().get(f"{BASE}/{path}", params=params)
    assert res.status_code == 200, res.text
    return res.json()


# ---- AC 1：在場人數 ----


def test_AC1_健身房在場42人容量60_回42比60_且與公開端點同一份數字(env):
    gym = env.venue("健身房", "entry", capacity=60)
    env.venue("泳池", "entry", capacity=40)
    env.venue("羽球場A", "reservation")
    for member_id in env.members(42):
        env.entry(gym, member_id, at(11, 5, 9), None)
    items = get(env, "occupancy")
    assert [(i["name"], i["current"], i["capacity"]) for i in items] == [("健身房", 42, 60), ("泳池", 0, 40)]
    assert items == env.client("guest").get("/api/v1/venues/occupancy").json()


# ---- AC 2：使用率 ----


def test_AC2_羽球場A只計三種狀態共28小時_使用率為28除以14乘天數(env):
    a = env.venue("羽球場A", "reservation", open_="08:00", close="22:00")  # 每日開放 14 小時
    env.venue("羽球場B", "reservation", open_="09:00", close="21:00")  # 12 小時、無預約
    env.reservation(a, at(11, 2, 8), 4, "confirmed")
    env.reservation(a, at(11, 3, 8), 8, "confirmed")
    env.reservation(a, at(11, 4, 8), 10, "completed")
    env.reservation(a, at(11, 5, 8), 6, "in_use")  # 以上 28 小時
    env.reservation(a, at(11, 6, 8), 2, "cancelled")
    env.reservation(a, at(11, 7, 8), 2, "no_show")
    env.reservation(a, at(11, 8, 8), 2, "pending_payment")
    env.reservation(a, at(10, 31, 8), 2, "confirmed")  # 期間外
    env.reservation(a, at(12, 1, 8), 2, "confirmed")  # 期間外
    body = get(env, "utilization")
    assert body["period"] == {"date_from": "2026-11-01", "date_to": "2026-11-30", "days": 30}
    va, vb = body["reservation_venues"]
    assert (va["name"], va["reserved_hours"], va["open_hours_per_day"], va["reservation_count"]) == ("羽球場A", 28, 14, 4)
    assert va["open_hours"] == 14 * 30
    assert va["rate"] == pytest.approx(28 / (14 * 30))
    assert (vb["reserved_hours"], vb["rate"]) == (0, 0)


def test_使用率_指定期間的天數與分母(env):
    a = env.venue("羽球場A", "reservation")
    env.reservation(a, at(11, 2, 8), 4, "confirmed")
    v = get(env, "utilization", **{"from": "2026-11-02", "to": "2026-11-08"})["reservation_venues"][0]
    assert v["open_hours"] == 14 * 7 and v["rate"] == pytest.approx(4 / (14 * 7))


def test_入場制場地回入場人次與尖峰在場人數_相對容量(env):
    gym = env.venue("健身房", "entry", capacity=10)
    env.venue("泳池", "entry", capacity=40)
    m = env.members(5)
    env.entry(gym, m[0], at(11, 2, 10), at(11, 2, 12))
    env.entry(gym, m[1], at(11, 2, 11), at(11, 2, 13))
    env.entry(gym, m[2], at(11, 2, 11, 30), at(11, 2, 11, 45))  # 11:30 同時 3 人
    env.entry(gym, m[3], at(11, 3, 9), None)  # 尚未離場，算到期間末
    env.entry(gym, m[4], at(10, 31, 22), at(11, 1, 1))  # 期間前入場、期間內離場：不計人次，但與期間重疊
    env.entry(gym, m[0], at(12, 1, 9), at(12, 1, 10))  # 期間外
    gym_row, pool_row = get(env, "utilization")["entry_venues"]
    assert (gym_row["name"], gym_row["visits"], gym_row["peak_occupancy"], gym_row["capacity"]) == ("健身房", 4, 3, 10)
    assert gym_row["peak_rate"] == pytest.approx(0.3)
    assert (pool_row["visits"], pool_row["peak_occupancy"], pool_row["peak_rate"]) == (0, 0, 0)


# ---- AC 3：滿班率 ----


def test_AC3_兩場次名額各10_有效人數8與6_滿班率14比20(env):
    room = env.venue("教室", "course")
    course = env.course("瑜伽", 10, room)
    s1 = env.session(course, room, at(11, 10, 9))
    s2 = env.session(course, room, at(11, 11, 9))
    env.enroll(s1, {"enrolled": 5, "attended": 3, "cancelled": 2, "waitlisted": 1, "pending_payment": 1})  # 有效 8
    env.enroll(s2, {"enrolled": 2, "attended": 2, "absent": 2, "cancelled": 1})  # 有效 6
    body = get(env, "fill-rate")
    assert (body["seat_total"], body["filled"], body["session_count"]) == (20, 14, 2)
    assert body["rate"] == pytest.approx(14 / 20)
    assert [(c["name"], c["seat_total"], c["filled"]) for c in body["courses"]] == [("瑜伽", 20, 14)]


def test_滿班率_停課場次與期間外場次不計入分子分母(env):
    room = env.venue("教室", "course")
    course = env.course("瑜伽", 10, room)
    ok = env.session(course, room, at(11, 10, 9))
    off = env.session(course, room, at(11, 11, 9), status="cancelled")
    out = env.session(course, room, at(12, 2, 9))
    env.enroll(ok, {"enrolled": 4})
    env.enroll(off, {"enrolled": 3})
    env.enroll(out, {"enrolled": 3})
    body = get(env, "fill-rate")
    assert (body["seat_total"], body["filled"], body["session_count"]) == (10, 4, 1)


def test_滿班率_有場次但無人報名為0_沒有場次分母為0時rate為null(env):
    room = env.venue("教室", "course")
    empty = get(env, "fill-rate")
    assert empty["rate"] is None and (empty["seat_total"], empty["filled"], empty["courses"]) == (0, 0, [])
    env.session(env.course("瑜伽", 10, room), room, at(11, 10, 9))
    body = get(env, "fill-rate")
    assert body["rate"] == 0 and body["seat_total"] == 10 and body["courses"][0]["rate"] == 0


# ---- AC 4：營收 ----


def test_AC4_付款減退款_三種來源分列並給總額(env):
    env.pay("reservation", 1000, at(11, 3, 10))
    env.pay("member_ticket", 2000, at(11, 3, 11))
    env.pay("enrollment", 800, at(11, 3, 12))
    env.pay("reservation", 200, at(11, 4, 10), kind="refund")
    env.pay("enrollment", 400, at(11, 4, 11), kind="refund")
    body = get(env, "revenue")
    assert {r["source_type"]: (r["payments"], r["refunds"], r["net"]) for r in body["rows"]} == {
        "reservation": (1000, 200, 800), "member_ticket": (2000, 0, 2000), "enrollment": (800, 400, 400),
    }
    assert body["total"] == 3200


def test_營收_期間邊界以台北日界_含起日0點_不含迄日次日0點(env):
    env.pay("reservation", 100, at(11, 1, 0, 0))  # 含
    env.pay("reservation", 10, at(11, 30, 23, 59))  # 含
    env.pay("reservation", 1000, at(12, 1, 0, 0))  # 不含
    env.pay("reservation", 10000, at(10, 31, 23, 59))  # 不含
    assert get(env, "revenue")["total"] == 110


def test_營收_退款多於付款時淨額為負數如實回(env):
    env.pay("member_ticket", 300, at(11, 4, 10), kind="refund")
    body = get(env, "revenue")
    assert body["total"] == -300 and next(r for r in body["rows"] if r["source_type"] == "member_ticket")["net"] == -300


# ---- AC 5：預設本月（台北時間） ----


@pytest.mark.parametrize("path", ["utilization", "fill-rate", "revenue"])
def test_AC5_未指定期間預設台北本月(env, path):
    assert get(env, path)["period"] == {"date_from": "2026-11-01", "date_to": "2026-11-30", "days": 30}


def test_AC5_以台北時間判定本月_月底深夜仍是當月_跨月後換月(env):
    env.app.state.clock.set(at(11, 30, 23, 30))  # UTC 已是 15:30（仍 11/30），台北尚未跨月
    assert get(env, "revenue")["period"]["date_to"] == "2026-11-30"
    env.app.state.clock.set(at(12, 1, 0, 10))  # UTC 仍是 11/30，台北已是 12/1
    assert get(env, "revenue")["period"] == {"date_from": "2026-12-01", "date_to": "2026-12-31", "days": 31}


def test_只給一端時另一端取該日所在月份的月初或月底(env):
    assert get(env, "revenue", **{"from": "2026-12-10"})["period"]["date_to"] == "2026-12-31"
    assert get(env, "revenue", to="2026-12-10")["period"]["date_from"] == "2026-12-01"


# ---- 壞參數（400）與權限優先 ----


@pytest.mark.parametrize("path", ["utilization", "fill-rate", "revenue"])
@pytest.mark.parametrize(
    "params",
    [{"from": "abc"}, {"to": "2026-13-40"}, {"from": "2026-11-10", "to": "2026-11-01"}, {"from": "1999-12-31"}, {"to": "2101-01-01"}],
)
def test_壞參數回400_VALIDATION_ERROR(env, path, params):
    res = env.om().get(f"{BASE}/{path}", params=params)
    assert res.status_code == 400 and res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "abc" not in res.text  # 訊息不含使用者輸入值


@pytest.mark.parametrize("path", ["utilization", "fill-rate", "revenue"])
@pytest.mark.parametrize("who", ["member", "front_desk", "coach", "sys_admin"])
def test_無權者帶壞參數也是403_不先回400(env, path, who):
    res = env.client(who).get(f"{BASE}/{path}", params={"from": "abc"})
    assert res.status_code == 403
    assert env.client("guest").get(f"{BASE}/{path}", params={"from": "abc"}).status_code == 401


# ---- AC 6：與明細逐筆加總比對 ----


def _rows(env, sql, **params):
    with env.engine.connect() as c:
        return [dict(r) for r in c.execute(text(sql), params).mappings()]


def _peak_by_sampling(entries, start, end):
    """另一種算法：只在「期間開始」與「各筆期間內入場時刻」取樣，數當下有幾人在場。"""
    sample_points = [start] + [e["entry_at"] for e in entries if start <= e["entry_at"] < end]

    def inside(e, t):
        return e["entry_at"] <= t and (e["exit_at"] is None or e["exit_at"] > t)

    return max((sum(inside(e, t) for e in entries) for t in sample_points), default=0)


def test_AC6_儀表板數字與明細逐筆加總一致(env):
    # 資料：預約制場地、入場制場地、課程、付款
    a = env.venue("羽球場A", "reservation", open_="08:00", close="22:00")
    b = env.venue("羽球場B", "reservation", open_="09:00", close="21:00")
    gym = env.venue("健身房", "entry", capacity=20)
    room = env.venue("教室", "course")
    for venue, day, hours, status in [
        (a, 2, 3, "confirmed"), (a, 3, 2, "completed"), (a, 4, 1, "cancelled"), (a, 9, 4, "in_use"),
        (b, 2, 5, "confirmed"), (b, 3, 2, "no_show"), (b, 12, 3, "completed"),
    ]:
        env.reservation(venue, at(11, day, 9), hours, status)
    m = env.members(6)
    for i, (d, h1, h2) in enumerate([(2, 9, 11), (2, 10, 12), (2, 10, 11), (3, 15, 18), (3, 16, 17)]):
        env.entry(gym, m[i], at(11, d, h1), at(11, d, h2))
    env.entry(gym, m[5], at(11, 4, 8), None)
    env.entry(gym, m[0], at(10, 30, 23), at(11, 1, 2))
    c1, c2 = env.course("瑜伽", 12, room), env.course("游泳", 8, room)
    for course, day, counts in [
        (c1, 10, {"enrolled": 4, "attended": 2, "waitlisted": 3}),
        (c1, 11, {"absent": 3, "cancelled": 2}),
        (c2, 12, {"attended": 5, "pending_payment": 1}),
    ]:
        env.enroll(env.session(course, room, at(11, day, 9)), counts)
    for st, amount, day, kind in [
        ("reservation", 600, 2, "payment"), ("reservation", 300, 3, "payment"), ("reservation", 150, 4, "refund"),
        ("member_ticket", 1200, 5, "payment"), ("member_ticket", 400, 6, "refund"),
        ("enrollment", 500, 10, "payment"), ("enrollment", 500, 11, "payment"), ("enrollment", 500, 12, "refund"),
    ]:
        env.pay(st, amount, at(11, day, 10), kind=kind)

    start, end, days = at(11, 1), at(12, 1), 30
    # 預約使用率：明細為 reservation 列
    util = get(env, "utilization")
    detail = _rows(env, "SELECT venue_id, status, start_at, end_at FROM reservation WHERE use_date BETWEEN '2026-11-01' AND '2026-11-30'")
    for row in util["reservation_venues"]:
        hours = sum(
            (r["end_at"] - r["start_at"]).total_seconds() / 3600
            for r in detail
            if r["venue_id"] == row["venue_id"] and r["status"] in ("confirmed", "in_use", "completed")
        )
        assert row["reserved_hours"] == pytest.approx(hours)
        daily = 14 if row["name"] == "羽球場A" else 12
        assert row["rate"] == pytest.approx(hours / (daily * days))
    # 入場人次與尖峰：明細為 entry 列
    entries = _rows(env, "SELECT venue_id, entry_at, exit_at FROM entry WHERE venue_id = :v", v=gym)
    gym_row = util["entry_venues"][0]
    assert gym_row["visits"] == sum(1 for e in entries if start <= e["entry_at"] < end)
    assert gym_row["peak_occupancy"] == _peak_by_sampling(entries, start, end)
    # 滿班率：明細為 enrollment 列
    fill = get(env, "fill-rate")
    sessions = _rows(env, "SELECT x.id, x.course_id, c.seat_limit FROM course_session x JOIN course c ON c.id = x.course_id WHERE x.status='open'")
    enrolls = _rows(env, "SELECT session_id, status FROM enrollment")
    for row in fill["courses"]:
        mine = [s for s in sessions if s["course_id"] == row["course_id"]]
        assert row["seat_total"] == sum(s["seat_limit"] for s in mine)
        assert row["filled"] == sum(
            1 for e in enrolls if e["status"] in ("enrolled", "attended", "absent") and e["session_id"] in {s["id"] for s in mine}
        )
    assert fill["filled"] == sum(r["filled"] for r in fill["courses"]) == 4 + 2 + 3 + 5
    # 營收：明細為付款紀錄 API（營運主管看全部），逐筆加總
    items, offset = [], 0
    while True:
        page = env.om().get("/api/v1/payments", params={"date_from": "2026-11-01", "date_to": "2026-11-30", "limit": 100, "offset": offset}).json()
        items += page["items"]
        offset += 100
        if offset >= page["total"]:
            break
    rev = get(env, "revenue")
    for row in rev["rows"]:
        paid = sum(i["amount"] for i in items if i["source_type"] == row["source_type"] and i["type"] == "payment")
        refunded = sum(i["amount"] for i in items if i["source_type"] == row["source_type"] and i["type"] == "refund")
        assert (row["payments"], row["refunds"], row["net"]) == (paid, refunded, paid - refunded)
    assert rev["total"] == sum(i["amount"] if i["type"] == "payment" else -i["amount"] for i in items)
