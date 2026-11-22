"""Story 7.3：違規紀錄查詢與撤銷（AC1～AC9）、以違規 id 判斷（D1）、撤銷後不自動重新停權（D2）、
查詢權限（D3）、revoke_by_source（D5）、停權檢查的測試缺口。"""
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.compliance import public as compliance
from app.modules.identity.notification_service import NotificationService
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from app.platform.notify import register_notifier
from app.platform.uow import UnitOfWork
from tests.integration.test_reservations import PW, NOW, at, book, client, code, env, mid  # noqa: F401  env 為 fixture
from tests.integration.test_suspension import minutes, notes, pts, rec, suspensions

pytestmark = pytest.mark.integration
REVOKE = "/api/v1/violations/{}/revoke"
LIST = "/api/v1/violations"


@pytest.fixture(autouse=True)
def _notifier():
    register_notifier(NotificationService())


def revoke(app, vid, reason="申訴成立", who="front_desk"):
    return client(app, who).post(REVOKE.format(vid), json={"reason": reason})


def member_no(engine, email="m@x.com"):
    with engine.connect() as c:
        return c.execute(text("SELECT member_no FROM member WHERE email=:e"), {"e": email}).scalar_one()


def vio(engine, vid):
    with engine.connect() as c:
        return dict(c.execute(text("SELECT * FROM violation WHERE id=:i"), {"i": vid}).mappings().one())


def add_staff(engine, role, username):
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:n,:r,'0900000009',:u,:h)"),
            {"n": username, "r": role, "u": username, "h": hash_password(PW)},
        )


def staff_id(engine, username="front_desk"):
    with engine.connect() as c:
        return c.execute(text("SELECT id FROM staff WHERE username=:u"), {"u": username}).scalar_one()


def same_tick(engine, m, n, start_sid=100, now=NOW):
    """同一個 now 連續記 n 筆（模擬同一次排程處理多筆），回傳違規 id 清單。"""
    return [rec(engine, m, start_sid + i, now) for i in range(n)]


# ---- AC1、AC2：查詢 ----

def test_AC1_會員看自己的違規_含已撤銷與原因(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v1 = rec(engine, m, 1, minutes(0))
    rec(engine, m, 2, minutes(1))
    other = rec(engine, mid(engine, "o@x.com"), 3, minutes(2))
    assert revoke(app, v1).status_code == 200
    res = client(app, "m@x.com").get(LIST)
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 2 and other not in [i["id"] for i in items]
    by_id = {i["id"]: i for i in items}
    assert by_id[v1]["revoked"] is True and by_id[v1]["revoke_reason"] == "申訴成立" and by_id[v1]["revoked_at"]
    assert by_id[v1]["revoked_by_name"] is None, "會員看不到撤銷人"
    rest = [i for i in items if i["id"] != v1][0]
    assert rest["revoked"] is False and rest["revoke_reason"] is None
    assert [i["id"] for i in items] == sorted((i["id"] for i in items), reverse=True)  # 新到舊
    assert set(rest) == {"id", "source_type", "source_id", "reason", "occurred_at", "revoked", "revoke_reason", "revoked_at", "revoked_by_name"}


def test_AC2_會員指定他人編號_403_指定自己可以(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    rec(engine, m, 1, minutes(0))
    c = client(app, "m@x.com")
    res = c.get(LIST, params={"member": member_no(engine, "o@x.com")})
    assert res.status_code == 403 and code(res) == "FORBIDDEN" and "items" not in res.text
    assert c.get(LIST, params={"member": member_no(engine, "m@x.com")}).status_code == 200
    assert c.get(LIST, params={"member": "M999999"}).status_code == 403  # 不存在的編號也是 403，不洩漏


def test_D3_員工依會員編號查_含撤銷人_缺或查無或格式錯誤(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = rec(engine, m, 1, minutes(0))
    rec(engine, m, 2, minutes(1))
    assert revoke(app, v).status_code == 200
    add_staff(engine, "ops_manager", "ops")
    for who in ("front_desk", "ops"):
        res = client(app, who).get(LIST, params={"member": member_no(engine)})
        assert res.status_code == 200 and len(res.json()["items"]) == 2
        assert {i["revoked_by_name"] for i in res.json()["items"]} == {"fd", None}
    fd = client(app, "front_desk")
    assert fd.get(LIST).status_code == 400
    assert fd.get(LIST, params={"member": "M999999"}).status_code == 404
    assert fd.get(LIST, params={"member": "bad"}).status_code == 400


def test_D3_教練與系統管理員GET_403先於參數驗證_訪客401(env):
    app, engine = env
    add_staff(engine, "coach", "coach")
    mid(engine, "m@x.com")
    for who in ("coach", "sys_admin"):
        for params in ({}, {"member": member_no(engine)}, {"member": "bad"}):
            res = client(app, who).get(LIST, params=params)
            assert res.status_code == 403 and code(res) == "FORBIDDEN", (who, params)
    assert client(app, "guest").get(LIST).status_code == 401


# ---- AC3～AC4、AC7：撤銷 ----

@pytest.mark.parametrize("reason", ["", "   ", "\n\t "])
def test_AC3_原因空白_422_REASON_REQUIRED_狀態不變(env, reason):
    app, engine = env
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    res = revoke(app, v, reason)
    assert res.status_code == 422 and code(res) == "REASON_REQUIRED"
    row = vio(engine, v)
    assert row["revoked"] is False and row["revoke_reason"] is None and row["revoked_by"] is None


def test_AC4_撤銷成功_三欄皆有值_不發通知(env):
    app, engine = env
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    before = len(notes(engine))
    res = revoke(app, v, "  申訴成立  ")
    assert res.status_code == 200
    body = res.json()
    assert body["revoked"] is True and body["revoke_reason"] == "申訴成立" and body["revoked_by_name"] == "fd"
    row = vio(engine, v)
    assert row["revoked"] is True and row["revoke_reason"] == "申訴成立"
    assert row["revoked_by"] == staff_id(engine) and row["revoked_at"] == NOW
    assert len(notes(engine)) == before, "撤銷違規與取消停權都不發通知"


def test_AC7_已撤銷再撤銷_409_ALREADY_REVOKED(env):
    app, engine = env
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    assert revoke(app, v).status_code == 200
    res = revoke(app, v, "再撤一次")
    assert res.status_code == 409 and code(res) == "ALREADY_REVOKED"
    assert vio(engine, v)["revoke_reason"] == "申訴成立", "第二次不得覆蓋原因"


def test_撤銷不存在的違規_404(env):
    app, engine = env
    res = revoke(app, 999999)
    assert res.status_code == 404 and code(res) == "NOT_FOUND"


@pytest.mark.parametrize("who", ["m@x.com", "sys_admin", "coach", "guest"])
def test_AC8_會員教練系統管理員403_訪客401_狀態不變(env, who):
    app, engine = env
    add_staff(engine, "coach", "coach")
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    res = revoke(app, v, who=who)
    assert res.status_code == (401 if who == "guest" else 403)
    assert code(res) == ("UNAUTHENTICATED" if who == "guest" else "FORBIDDEN") and "revoke_reason" not in res.text
    assert vio(engine, v)["revoked"] is False


def test_AC8_營運主管可以撤銷(env):
    app, engine = env
    add_staff(engine, "ops_manager", "ops")
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    assert revoke(app, v, who="ops").status_code == 200
    assert vio(engine, v)["revoked_by"] == staff_id(engine, "ops")


# ---- AC5、AC6：取消停權 ----

@pytest.mark.rule("R7")
def test_AC5_撤銷觸發集合內任一筆_停權取消_點數回到停權前的計算(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    for i in range(3):  # 觸發集合內三筆；撤銷第 1、2、3 筆各測一次
        with engine.begin() as c:
            c.execute(text("DELETE FROM notification"))
            c.execute(text("DELETE FROM suspension"))
            c.execute(text("DELETE FROM violation"))
        ids = [rec(engine, m, 100 + j, minutes(j)) for j in range(3)]
        assert len(suspensions(engine)) == 1 and pts(engine, m) == 0
        assert revoke(app, ids[i]).status_code == 200
        assert suspensions(engine)[0]["cancelled"] is True, f"撤銷第 {i + 1} 筆應取消停權"
        assert pts(engine, m) == 2, "停權前的計算：其餘 2 筆未撤銷違規"


@pytest.mark.rule("R7")
def test_AC6_停權之後才記的違規被撤銷_停權不取消(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    for j in range(3):
        rec(engine, m, 100 + j, minutes(j))
    after = rec(engine, m, 200, minutes(5))
    assert pts(engine, m, minutes(5)) == 1
    assert revoke(app, after).status_code == 200
    assert suspensions(engine)[0]["cancelled"] is False
    assert pts(engine, m) == 0


def test_AC9_撤銷後同來源再記點_可新增一筆(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v1 = rec(engine, m, 1, minutes(0))
    with Session(engine) as session, session.begin():  # 未撤銷時同來源不重複記點
        assert compliance.record_violation(UnitOfWork(session, minutes(1)), m, "reservation", 1, "no_show", minutes(1), "羽球場A", minutes(1)) is None
    assert revoke(app, v1).status_code == 200
    v2 = rec(engine, m, 1, minutes(2))
    assert v2 != v1
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM violation WHERE source_id=1")).scalar_one() == 2
    assert pts(engine, m, minutes(2)) == 1


# ---- D1：同一次排程多筆違規 ----

def test_D1_同一時間記五筆_第三筆觸發_點數不少算也不誤判(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 5)  # created_at 全部相同；v[2] 觸發停權
    (s,) = suspensions(engine)
    assert s["trigger_violation_id"] == v[2]
    assert pts(engine, m, NOW) == 2, "舊算法（created_at）此處會算成 0"
    assert revoke(app, v[3]).status_code == 200  # 停權之後記的 → 停權不變
    assert suspensions(engine)[0]["cancelled"] is False
    assert pts(engine, m, NOW) == 1
    assert revoke(app, v[1]).status_code == 200  # 觸發集合內 → 取消
    assert suspensions(engine)[0]["cancelled"] is True
    assert pts(engine, m, NOW) == 3  # v1、v3、v4 → ids v[0]、v[2]、v[4]


def test_D1_觸發集合邊界_觸發那一筆本身也在集合內(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 3)
    assert revoke(app, v[2]).status_code == 200  # 邊界：id == trigger_violation_id
    assert suspensions(engine)[0]["cancelled"] is True


def test_D1_第二次停權的觸發集合不含第一次的違規(env):
    """上一次未取消停權之前的違規不在這一次的集合內：撤銷它不取消目前的停權。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    first = same_tick(engine, m, 3)
    app.state.clock = FixedClock(at("2026-12-10", 10))  # 第一次停權期滿
    base = at("2026-12-10", 10)
    second = same_tick(engine, m, 3, start_sid=200, now=base)
    assert [s["trigger_violation_id"] for s in suspensions(engine)] == [first[2], second[2]]
    assert pts(engine, m, base) == 0
    assert revoke(app, first[0]).status_code == 200  # 第一次集合內，但最近一次是第二次
    assert [s["cancelled"] for s in suspensions(engine)] == [False, False]
    assert revoke(app, second[0]).status_code == 200  # 第二次集合內 → 取消第二次
    assert [s["cancelled"] for s in suspensions(engine)] == [False, True]
    assert pts(engine, m, base) == 2, "退回第一次停權後：第二次集合剩下的 2 筆未撤銷違規"


# ---- D2：撤銷後不自動重新停權 ----

def test_D2_取消停權後點數仍達門檻_不自動停權_下一次記點才判斷(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 3)
    for j in range(3):  # 停權中再 3 點
        same_tick(engine, m, 1, start_sid=300 + j)
    assert revoke(app, v[1]).status_code == 200
    assert pts(engine, m, NOW) == 5 and len(suspensions(engine)) == 1
    assert suspensions(engine)[0]["cancelled"] is True
    with Session(engine) as session, session.begin():
        assert compliance.active_suspension(UnitOfWork(session, NOW), m, NOW.date()) is None
    rec(engine, m, 400, minutes(5))  # 下一次記點才判斷
    assert len(suspensions(engine)) == 2
    assert suspensions(engine)[1]["trigger_violation_id"] > v[2]
    assert pts(engine, m, minutes(5)) == 0


def test_D2_撤銷後會員可以預約(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 3)
    assert code(book(app, engine, day="2026-11-06")) == "SUSPENDED"
    assert revoke(app, v[0]).status_code == 200
    assert book(app, engine, day="2026-11-06").status_code == 201


def test_已期滿的停權_撤銷其觸發違規_停權不動_點數不變(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 3)
    app.state.clock = FixedClock(at("2026-12-10", 10))  # 結束日 12/04 已過
    assert revoke(app, v[1]).status_code == 200
    assert vio(engine, v[1])["revoked"] is True
    assert suspensions(engine)[0]["cancelled"] is False
    assert pts(engine, m, at("2026-12-10", 10)) == 0


# ---- D5：revoke_by_source ----

def _by_source(engine, source_id, reason="點名更正", actor=None, now=NOW, source_type="reservation"):
    with Session(engine) as session, session.begin():
        return compliance.revoke_by_source(UnitOfWork(session, now), source_type, source_id, actor or staff_id(engine, "front_desk"), reason)


def test_D5_revoke_by_source_成功_記actor_不檢查權限鍵(env):
    app, engine = env
    add_staff(engine, "coach", "coach")
    coach = staff_id(engine, "coach")
    v = rec(engine, mid(engine, "m@x.com"), 7, minutes(0))
    before = len(notes(engine))
    assert _by_source(engine, 7, actor=coach) == v
    row = vio(engine, v)
    assert row["revoked"] and row["revoked_by"] == coach and row["revoke_reason"] == "點名更正" and row["revoked_at"] == NOW
    assert len(notes(engine)) == before


def test_D5_revoke_by_source_找不到或已撤銷_回None_不報錯(env):
    app, engine = env
    v = rec(engine, mid(engine, "m@x.com"), 7, minutes(0))
    assert _by_source(engine, 999) is None
    assert _by_source(engine, 7, source_type="enrollment") is None
    assert _by_source(engine, 7) == v
    assert _by_source(engine, 7) is None
    assert vio(engine, v)["revoke_reason"] == "點名更正"


def test_D5_revoke_by_source_原因空白拋REASON_REQUIRED(env):
    app, engine = env
    rec(engine, mid(engine, "m@x.com"), 7, minutes(0))
    with pytest.raises(DomainError) as e:
        _by_source(engine, 7, reason="  ")
    assert e.value.code == "REASON_REQUIRED"


def test_D5_revoke_by_source_同樣會取消停權(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    same_tick(engine, m, 3, start_sid=50)
    assert _by_source(engine, 51) is not None
    assert suspensions(engine)[0]["cancelled"] is True


# ---- 7.2 留下的停權檢查缺口 ----

def test_尚未開始的停權不擋預約(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    v = rec(engine, m, 1, minutes(0))
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) VALUES (:m,'2026-11-20','2026-12-19',:n,:v)"),
            {"m": m, "n": NOW, "v": v},
        )
    assert book(app, engine, day="2026-11-06").status_code == 201


def test_已取消的停權不擋預約_也不擋新停權(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    same_tick(engine, m, 3)
    with engine.begin() as c:
        c.execute(text("UPDATE suspension SET cancelled=true"))
    assert book(app, engine, day="2026-11-06").status_code == 201
    same_tick(engine, m, 3, start_sid=500, now=minutes(5))
    assert [s["cancelled"] for s in suspensions(engine)] == [True, False]


def test_重疊停權_判定與點數基準用同一個排序(env):
    """兩筆都有效且未取消時（只可能手動造成）：以 trigger_violation_id 最大者為準，點數基準與停權判定一致。"""
    app, engine = env
    m = mid(engine, "m@x.com")
    v = same_tick(engine, m, 4)
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) VALUES (:m,'2026-11-01','2026-12-31',:n,:v)"),
            {"m": m, "n": NOW, "v": v[1]},
        )
    with Session(engine) as session, session.begin():
        s = compliance.active_suspension(UnitOfWork(session, NOW), m, NOW.date())
        assert s.trigger_violation_id == v[2], "trigger 最大者（較新的一次）為準"
    assert pts(engine, m, NOW) == 1  # 基準＝v[2]，之後只有 v[3]


# ---- 審查補強（Story 7.3 code review）----

@pytest.mark.parametrize(
    "clock_at, cancelled",
    [
        (at("2026-12-04", 23, 59), True),   # 結束日當天（與 find_active_suspension 同：end_date 含當日）
        (at("2026-12-05", 0, 0), False),    # 結束日隔天：已期滿，只撤銷違規
    ],
)
def test_D4_停權結束日當天可取消_隔天不取消(env, clock_at, cancelled):
    app, engine = env
    v = same_tick(engine, mid(engine, "m@x.com"), 3)  # 停權 2026-11-05 ～ 2026-12-04
    assert str(suspensions(engine)[0]["end_date"]) == "2026-12-04"
    app.state.clock = FixedClock(clock_at)
    assert revoke(app, v[1]).status_code == 200
    assert suspensions(engine)[0]["cancelled"] is cancelled


def test_D4_停權尚未開始_撤銷其觸發違規_停權不動(env):
    """D4 條件為 start_date ≤ 今天 ≤ end_date：尚未開始的停權不在「仍在期內」，只撤銷違規。"""
    app, engine = env
    v = same_tick(engine, mid(engine, "m@x.com"), 3)
    with engine.begin() as c:
        c.execute(text("UPDATE suspension SET start_date='2026-11-20', end_date='2026-12-19'"))
    assert revoke(app, v[1]).status_code == 200
    assert suspensions(engine)[0]["cancelled"] is False


def test_D1_觸發集合下界_撤銷上一次停權的觸發違規_不取消目前停權(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    first = same_tick(engine, m, 3)
    base = at("2026-12-10", 10)
    app.state.clock = FixedClock(base)  # 第一次停權期滿
    second = same_tick(engine, m, 3, start_sid=200, now=base)
    assert [s["trigger_violation_id"] for s in suspensions(engine)] == [first[2], second[2]]
    assert revoke(app, first[2]).status_code == 200  # id == previous_trigger_id：不在第二次的集合內
    assert [s["cancelled"] for s in suspensions(engine)] == [False, False]
    assert revoke(app, second[0]).status_code == 200  # 第二次集合的第一筆（id 緊接在上一次觸發之後）
    assert [s["cancelled"] for s in suspensions(engine)] == [False, True]


def test_D7_排序_時間新到舊_同時間依id新到舊(env):
    app, engine = env
    m = mid(engine, "m@x.com")
    late = rec(engine, m, 1, minutes(10))   # id 最小但時間最晚
    early = rec(engine, m, 2, minutes(0))
    tie = rec(engine, m, 3, minutes(0))     # 與 early 同時間、id 較大
    res = client(app, "m@x.com").get(LIST)
    assert [i["id"] for i in res.json()["items"]] == [late, tie, early]
    res = client(app, "front_desk").get(LIST, params={"member": member_no(engine)})
    assert [i["id"] for i in res.json()["items"]] == [late, tie, early]


@pytest.mark.parametrize("who", ["coach", "sys_admin"])
@pytest.mark.parametrize("body", [{}, {"reason": 5}, {"reason": "x" * 501}, {"reason": "a", "extra": 1}])
def test_D3_POST撤銷_教練與系統管理員403先於body驗證(env, who, body):
    app, engine = env
    add_staff(engine, "coach", "coach")
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    res = client(app, who).post(REVOKE.format(v), json=body)
    assert res.status_code == 403 and code(res) == "FORBIDDEN"
    assert client(app, who).post(REVOKE.format("abc"), json={"reason": "x"}).status_code == 403  # 非整數 id 也先 403
    assert vio(engine, v)["revoked"] is False


def test_撤銷原因含NUL字元_400_VALIDATION_ERROR_不是500(env):
    app, engine = env
    v = rec(engine, mid(engine, "m@x.com"), 1, minutes(0))
    res = revoke(app, v, "申訴\u0000成立")
    assert res.status_code == 400 and code(res) == "VALIDATION_ERROR"
    assert vio(engine, v)["revoked"] is False
