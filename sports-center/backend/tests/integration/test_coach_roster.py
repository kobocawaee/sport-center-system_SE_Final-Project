"""Story 8.7：教練課表（GET /coach/sessions）與報名名單（GET /sessions/{id}/roster）。"""
import pytest

from sqlalchemy import text

from tests.integration.test_courses import add_session, client, env, make  # noqa: F401
from tests.integration.test_enrollment import add_member, rows, seed_enrollment, setup

pytestmark = pytest.mark.integration
SCHEDULE = "/api/v1/coach/sessions"


def roster(c, sid):
    return c.get(f"/api/v1/sessions/{sid}/roster")


def test_課表只回自己的場次_C01兩場_C02一場(env):
    app, engine, ids, course, sid, _ = setup(env)
    s2 = add_session(engine, course["id"], ids["c01"], ids["韻律教室"], "'2026-11-09 10:00+08'::timestamptz")
    c2 = make(client(app, "ops_manager"), ids, name="C02課", coach_id=ids["c02"])
    s3 = add_session(engine, c2["id"], ids["c02"], ids["韻律教室"], "'2026-11-10 10:00+08'::timestamptz")
    got = client(app, "c01").get(SCHEDULE)
    assert got.status_code == 200, got.text
    assert [r["id"] for r in got.json()] == [sid, s2]
    assert [r["id"] for r in client(app, "c02").get(SCHEDULE).json()] == [s3]


def test_課表不列已停課與過去場次_當天已結束者仍列(env):
    app, engine, ids, course, sid, _ = setup(env)
    room = ids["韻律教室"]
    add_session(engine, course["id"], ids["c01"], room, "'2026-11-08 12:00+08'::timestamptz", status="cancelled")
    add_session(engine, course["id"], ids["c01"], room, "'2026-11-04 10:00+08'::timestamptz")  # 昨天
    today_done = add_session(engine, course["id"], ids["c01"], room, "'2026-11-05 08:00+08'::timestamptz")  # NOW=10:00，已結束
    got = client(app, "c01").get(SCHEDULE).json()
    assert [r["id"] for r in got] == [today_done, sid]


def test_課表含人數摘要(env):
    app, engine, ids, _, sid, _ = setup(env)
    seed_enrollment(engine, add_member(engine, "a@x.com"), sid, "enrolled")
    seed_enrollment(engine, add_member(engine, "b@x.com"), sid, "waitlisted")
    (row,) = client(app, "c01").get(SCHEDULE).json()
    assert (row["enrolled_count"], row["seat_limit"], row["waitlist_count"]) == (1, 2, 1)
    assert row["course_name"] == "瑜珈入門" and row["classroom_name"] == "韻律教室"


def test_課表人數含出席與缺席_不含待繳費_且與名單一致(env):
    app, engine, ids, _, sid, _ = setup(env)
    for i, st in enumerate(["enrolled", "attended", "absent", "pending_payment", "cancelled", "waitlisted"]):
        seed_enrollment(engine, add_member(engine, f"cnt{i}@x.com"), sid, st)
    c = client(app, "c01")
    (row,) = c.get(SCHEDULE).json()
    assert (row["enrolled_count"], row["waitlist_count"]) == (3, 1)
    assert row["enrolled_count"] == roster(c, sid).json()["enrolled_count"]


def test_沒有場次_回空陣列(env):
    app, *_ = env
    assert client(app, "c02").get(SCHEDULE).json() == []


def test_名單只列已報名_出席_缺席_摘要正確_且不含個資(env):
    app, engine, ids, _, sid, _ = setup(env)
    a, b, c, d, e, f = (add_member(engine, f"r{i}@x.com") for i in range(6))
    seed_enrollment(engine, a, sid, "enrolled")
    seed_enrollment(engine, b, sid, "enrolled")
    seed_enrollment(engine, c, sid, "waitlisted")
    seed_enrollment(engine, d, sid, "cancelled")
    seed_enrollment(engine, e, sid, "pending_payment")
    res = roster(client(app, "c01"), sid)
    assert res.status_code == 200, res.text
    body = res.json()
    assert [m["status"] for m in body["members"]] == ["enrolled", "enrolled"]
    assert (body["enrolled_count"], body["seat_limit"], body["waitlist_count"]) == (2, 2, 1)
    assert set(body["members"][0]) == {"enrollment_id", "member_no", "name", "status"}
    nos = rows(engine, "SELECT member_no FROM member WHERE id IN (:a,:b) ORDER BY member_no", a=a, b=b)
    assert [m["member_no"] for m in body["members"]] == [r["member_no"] for r in nos]

def test_名單不外洩電話與email(env):
    app, engine, ids, _, sid, _ = setup(env)
    m = add_member(engine, "secret-mail@x.com")
    with engine.begin() as c:  # add_member 的 name 即 email；改成不同的姓名，才能單獨斷言 email 不外洩
        c.execute(text("UPDATE member SET name='王小明', phone='0987654321' WHERE id=:m"), {"m": m})
    seed_enrollment(engine, m, sid, "enrolled")
    res = roster(client(app, "c01"), sid)
    assert res.status_code == 200 and "王小明" in res.text
    assert "0987654321" not in res.text and "secret-mail@x.com" not in res.text


def test_已出席與缺席也列在名單(env):
    app, engine, ids, _, sid, _ = setup(env)
    seed_enrollment(engine, add_member(engine, "p@x.com"), sid, "attended")
    seed_enrollment(engine, add_member(engine, "q@x.com"), sid, "absent")
    body = roster(client(app, "c01"), sid).json()
    assert sorted(m["status"] for m in body["members"]) == ["absent", "attended"]
    assert body["enrolled_count"] == 2


def test_查別人的場次或不存在的場次_404(env):
    app, engine, ids, _, sid, _ = setup(env)
    other = roster(client(app, "c02"), sid)
    missing = roster(client(app, "c02"), 999999)
    assert other.status_code == 404 and missing.status_code == 404
    assert other.json() == missing.json()


@pytest.mark.parametrize("who", ["member", "front_desk", "ops_manager", "sys_admin"])
def test_非教練_403(env, who):
    app, engine, ids, _, sid, _ = setup(env)
    c = client(app, who)
    assert c.get(SCHEDULE).status_code == 403 and roster(c, sid).status_code == 403


def test_訪客_401(env):
    app, engine, ids, _, sid, _ = setup(env)
    g = client(app, "guest")
    assert g.get(SCHEDULE).status_code == 401 and roster(g, sid).status_code == 401
