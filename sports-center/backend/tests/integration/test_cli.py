import pytest
from sqlalchemy import text

from app.cli.main import main
from app.main import create_app
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration


@pytest.fixture
def clean_engine(migrated_engine):
    truncate_business_tables(migrated_engine)
    try:
        yield migrated_engine
    finally:
        truncate_business_tables(migrated_engine)


def _settings(url, env="test"):
    return Settings(app_env=env, database_url=url)


def _count(engine, table):
    with engine.connect() as c:
        return c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def test_create_admin_成功(clean_engine, test_database_url):
    code = main(["create-admin", "--username", "admin", "--name", "管理員", "--password", "Admin1234"],
                _settings(test_database_url))
    assert code == 0
    with clean_engine.connect() as c:
        row = c.execute(text("SELECT role, status, password_hash FROM staff WHERE username='admin'")).one()
    assert row.role == "sys_admin" and row.status == "active"
    assert row.password_hash.startswith("$argon2")


def test_create_admin_弱密碼失敗(clean_engine, test_database_url, capsys):
    code = main(["create-admin", "--username", "admin", "--name", "管理員", "--password", "weakpw"],
                _settings(test_database_url))
    assert code != 0
    assert _count(clean_engine, "staff") == 0
    err = capsys.readouterr().err
    assert "密碼" in err and "weakpw" not in err


def test_create_admin_帳號格式與API共用_去空白並拒絕含空白(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["create-admin", "--username", "a b", "--name", "管理員", "--password", "Admin1234"], s) == 1
    assert _count(clean_engine, "staff") == 0
    assert main(["create-admin", "--username", " admin ", "--name", "管理員", "--password", "Admin1234"], s) == 0
    with clean_engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM staff WHERE username='admin'")).scalar_one() == 1


def test_create_admin_帳號重複失敗(clean_engine, test_database_url, capsys):
    args = ["create-admin", "--username", "admin", "--name", "管理員", "--password", "Admin1234"]
    assert main(args, _settings(test_database_url)) == 0
    assert main(args, _settings(test_database_url)) != 0
    assert _count(clean_engine, "staff") == 1
    err = capsys.readouterr().err
    assert "已存在" in err and "$argon2" not in err and "Admin1234" not in err


def test_seed_demo_兩次筆數不變(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "staff") == 7  # 4 位示範員工＋3 位示範教練
    assert _count(clean_engine, "member") == 2  # 示範會員＋示範長者
    with clean_engine.connect() as c:
        roles = {r[0] for r in c.execute(text("SELECT role FROM staff"))}
    assert roles == {"front_desk", "coach", "ops_manager", "sys_admin"}


def test_seed_demo_略過已存在的帳號(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["create-admin", "--username", "demo_admin", "--name", "X", "--password", "Admin1234"], s) == 0
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "staff") == 7
    assert _count(clean_engine, "member") == 2  # 示範會員＋示範長者


def test_seed_demo_production_拒絕(clean_engine, test_database_url, capsys):
    assert main(["seed-demo"], _settings(test_database_url, env="production")) != 0
    assert _count(clean_engine, "staff") == 0 and _count(clean_engine, "member") == 0
    assert "production" in capsys.readouterr().err


def test_路由表不含_cli_指令(test_database_url):
    app = create_app(_settings(test_database_url))
    paths = [getattr(r, "path", "") for r in app.routes]
    assert not [p for p in paths if "create-admin" in p or "seed-demo" in p]


def test_seed_demo_帳密與狀態與文件一致(clean_engine, test_database_url):
    from app.platform.auth import verify_password

    assert main(["seed-demo"], _settings(test_database_url)) == 0
    with clean_engine.connect() as c:
        staff = {r.username: r for r in c.execute(text("SELECT username, status, password_hash FROM staff"))}
        member = c.execute(text("SELECT password_hash FROM member WHERE email='demo.member@example.com'")).one()
    assert set(staff) == {
        "demo_front_desk", "demo_coach", "demo_ops", "demo_admin", "demo_coach_wang", "demo_coach_chen", "demo_coach_lin",
    }
    for r in staff.values():
        assert r.status == "active" and verify_password("Demo1234", r.password_hash)
    assert verify_password("Demo1234", member.password_hash)


def test_seed_registry_依序執行且冪等(clean_engine, test_database_url):
    from app.cli import seed

    order = []

    def extra(uow):
        order.append("extra")
        if not uow.session.execute(text("SELECT 1 FROM staff WHERE username='extra_seed'")).first():
            uow.session.execute(text(
                "INSERT INTO staff (name, role, phone, username, password_hash) "
                "VALUES ('x','coach','0900000001','extra_seed','h')"))

    seed._registry.append(("extra", extra))
    try:
        s = _settings(test_database_url)
        assert main(["seed-demo"], s) == 0
        assert main(["seed-demo"], s) == 0
    finally:
        seed._registry.pop()
    assert order == ["extra", "extra"]
    assert _count(clean_engine, "staff") == 8
    assert seed.seed_names()[0] == "staff-and-member"


def test_seed_demo_示範場地涵蓋三種使用方式且冪等(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "venue") == 7
    with clean_engine.connect() as c:
        names = {r[0] for r in c.execute(text("SELECT name FROM venue"))}
        modes = {r[0] for r in c.execute(text("SELECT usage_mode FROM venue"))}
        statuses = {r[0] for r in c.execute(text("SELECT status FROM venue"))}
    assert {"羽球場A", "羽球場B", "飛輪教室"} <= names
    with clean_engine.connect() as c:
        assert c.execute(text("SELECT usage_mode FROM venue WHERE name='飛輪教室'")).scalar_one() == "course"  # 不計入在場人數
    assert modes == {"reservation", "entry", "course"} and statuses == {"open"}


def test_seed_demo_示範票種四筆且冪等_改過的價格不被覆蓋(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    with clean_engine.begin() as c:
        c.execute(text("UPDATE ticket_type SET price = 1234 WHERE name = '泳池月票'"))
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "ticket_type") == 4
    with clean_engine.connect() as c:
        rows = {r[0]: r[1:] for r in c.execute(text(
            "SELECT t.name, v.name, t.kind, t.uses, t.valid_days, t.price FROM ticket_type t JOIN venue v ON v.id = t.venue_id"))}
    assert rows["健身房單次票"] == ("健身房", "single", None, 1, 150)
    assert rows["泳池單次票"] == ("泳池", "single", None, 1, 150)  # 與健身房單次票同價
    assert rows["健身房10次卡"] == ("健身房", "punch_card", 10, 90, 1000)
    assert rows["泳池月票"] == ("泳池", "monthly", None, 30, 1234)


def test_seed_demo_價格規則涵蓋預約制場地且冪等(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    with clean_engine.begin() as c:  # 管理員改過的價格不被覆蓋
        c.execute(text(
            "UPDATE price_rule SET price = 300 "
            "WHERE venue_id = (SELECT id FROM venue WHERE name='桌球室') AND time_type='weekday'"
        ))
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "price_rule") == 6
    with clean_engine.connect() as c:
        rows = {(r[0], r[1]): r[2] for r in c.execute(text(
            "SELECT v.name, p.time_type, p.price FROM price_rule p JOIN venue v ON v.id = p.venue_id"))}
    assert rows[("羽球場A", "weekday")] == 200 and rows[("羽球場B", "holiday")] == 400
    assert rows[("桌球室", "weekday")] == 300


def test_seed_demo_不覆蓋被改過狀態的示範場地(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    with clean_engine.begin() as c:
        c.execute(text("UPDATE venue SET status='maintenance' WHERE name='羽球場B'"))
    assert main(["seed-demo"], s) == 0
    with clean_engine.connect() as c:
        assert c.execute(text("SELECT status FROM venue WHERE name='羽球場B'")).scalar_one() == "maintenance"
    assert _count(clean_engine, "venue") == 7


def test_seed_demo_長者示範會員(clean_engine, test_database_url):
    from app.platform.auth import verify_password

    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    with clean_engine.connect() as c:
        c.execute(text("UPDATE member SET name = '改過的名字' WHERE email='demo.member@example.com'"))
        c.commit()
    assert main(["seed-demo"], s) == 0  # 再跑不重複、不改既有資料
    with clean_engine.connect() as c:
        senior = c.execute(text("SELECT category, password_hash FROM member WHERE email='demo.senior@example.com'")).one()
        assert c.execute(text("SELECT name FROM member WHERE email='demo.member@example.com'")).scalar_one() == "改過的名字"
    assert senior.category == "senior" and verify_password("Demo1234", senior.password_hash)
    assert _count(clean_engine, "member") == 2


# ---- seed-full-gym（Story 10.2）----

from datetime import date, datetime, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from app.platform.clock import FixedClock  # noqa: E402

_TAIPEI = ZoneInfo("Asia/Taipei")


def _at(hour, minute=0):
    return FixedClock(datetime(2026, 11, 5, hour, minute, tzinfo=_TAIPEI))


def _inside(engine):
    with engine.connect() as c:
        return c.execute(
            text("SELECT count(*) FROM entry e JOIN venue v ON v.id = e.venue_id WHERE v.name='健身房' AND e.exit_at IS NULL")
        ).scalar_one()


@pytest.fixture
def seeded(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    return s


def test_seed_full_gym_補到59人並重跑不超過(seeded, clean_engine, capsys):
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    assert _inside(clean_engine) == 59
    assert "展示專用" in capsys.readouterr().out
    before = (_count(clean_engine, "member"), _count(clean_engine, "member_ticket"), _count(clean_engine, "entry"))
    assert main(["seed-full-gym"], seeded, _at(10, 30)) == 0
    assert _inside(clean_engine) == 59
    assert before == (_count(clean_engine, "member"), _count(clean_engine, "member_ticket"), _count(clean_engine, "entry"))
    assert _count(clean_engine, "payment") == 0  # 展示專用：沒有付款紀錄


def test_seed_full_gym_每人有效票券與入場紀錄(seeded, clean_engine):
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    with clean_engine.connect() as c:
        rows = c.execute(
            text(
                "SELECT n.entry_at, mt.kind, mt.total_uses, mt.remaining_uses, mt.start_date, mt.end_date, mt.amount_payable "
                "FROM entry n JOIN member_ticket mt ON mt.id = n.member_ticket_id WHERE n.exit_at IS NULL"
            )
        ).all()
        distinct_members = c.execute(text("SELECT count(DISTINCT member_id) FROM entry")).scalar_one()
    assert len(rows) == 59 and distinct_members == 59
    for r in rows:
        assert r.entry_at == datetime(2026, 11, 5, 10, 0, tzinfo=_TAIPEI)
        assert (r.kind, r.total_uses, r.remaining_uses, r.amount_payable) == ("punch_card", 10, 9, 1000)
        assert (r.end_date - r.start_date).days == 89  # 到期日＝開始日＋90−1


def test_seed_full_gym_已有部分人在場只補差額(seeded, clean_engine):
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    with clean_engine.begin() as c:  # 測試前置：讓其中 10 人離場，模擬「部分在場」
        c.execute(text("UPDATE entry SET exit_at = entry_at + interval '10 minutes' WHERE id IN (SELECT id FROM entry ORDER BY id LIMIT 10)"))
    assert _inside(clean_engine) == 49
    assert main(["seed-full-gym"], seeded, _at(11)) == 0
    assert _inside(clean_engine) == 59
    assert _count(clean_engine, "member") == 1 + 1 + 59  # 補差額時重用已離場的示範會員，不另建人
    assert _count(clean_engine, "member_ticket") == 59  # 重用既有有效票，不另開新票


def test_seed_full_gym_部分在場時略過已在場的人(seeded, clean_engine):
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    with clean_engine.begin() as c:  # 讓 gym30～59 離場，gym01～29 仍在場（迴圈一開始就會遇到已在場的人）
        c.execute(
            text(
                "UPDATE entry SET exit_at = entry_at + interval '5 minutes' WHERE member_id IN "
                "(SELECT id FROM member WHERE email LIKE 'demo.gym%' AND email >= 'demo.gym30')"
            )
        )
    assert _inside(clean_engine) == 29
    assert main(["seed-full-gym"], seeded, _at(11)) == 0
    assert _inside(clean_engine) == 59
    with clean_engine.connect() as c:
        dup = c.execute(
            text("SELECT count(*) FROM (SELECT member_id FROM entry WHERE exit_at IS NULL GROUP BY member_id HAVING count(*) > 1) x")
        ).scalar_one()
    assert dup == 0


def test_seed_full_gym_非示範健身會員在場也算入人數(seeded, clean_engine):
    with clean_engine.begin() as c:  # 前置：demo.member 已在場（算進 59）
        mid = c.execute(text("SELECT id FROM member WHERE email='demo.member@example.com'")).scalar_one()
        tid = c.execute(
            text(
                "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, start_date, end_date, status, amount_payable, created_at) "
                "SELECT :m, t.id, t.venue_id, 'single', 1, 0, DATE '2026-11-05', DATE '2026-11-05', 'active', 150, now() FROM ticket_type t WHERE t.name='健身房單次票' RETURNING id"
            ),
            {"m": mid},
        ).scalar_one()
        c.execute(
            text("INSERT INTO entry (member_id, member_ticket_id, venue_id, entry_at) SELECT :m, :t, id, now() FROM venue WHERE name='健身房'"),
            {"m": mid, "t": tid},
        )
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    assert _inside(clean_engine) == 59  # 只補 58 人，不是 59


def test_seed_full_gym_場地不是開放狀態不寫入(seeded, clean_engine, capsys):
    with clean_engine.begin() as c:
        c.execute(text("UPDATE venue SET status='maintenance' WHERE name='健身房'"))
    assert main(["seed-full-gym"], seeded, _at(10)) == 1
    assert "開放時間" in capsys.readouterr().err
    assert _count(clean_engine, "entry") == 0


def test_seed_full_gym_超過59人不寫入(seeded, clean_engine, capsys):
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    with clean_engine.begin() as c:  # 測試前置：多一位在場（以現有示範會員補票補入場）
        mid = c.execute(text("SELECT id FROM member WHERE email='demo.member@example.com'")).scalar_one()
        tid = c.execute(
            text(
                "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, start_date, end_date, status, amount_payable, created_at) "
                "SELECT :m, t.id, t.venue_id, 'single', 1, 0, DATE '2026-11-05', DATE '2026-11-05', 'active', 150, now() FROM ticket_type t WHERE t.name='健身房單次票' RETURNING id"
            ),
            {"m": mid},
        ).scalar_one()
        c.execute(
            text("INSERT INTO entry (member_id, member_ticket_id, venue_id, entry_at) SELECT :m, :t, id, now() FROM venue WHERE name='健身房'"),
            {"m": mid, "t": tid},
        )
    assert _inside(clean_engine) == 60
    capsys.readouterr()
    assert main(["seed-full-gym"], seeded, _at(10)) == 0
    assert _inside(clean_engine) == 60
    assert "不需補人" in capsys.readouterr().out


@pytest.mark.parametrize("hour,minute", [(5, 59), (22, 0), (23, 30)])
def test_seed_full_gym_不在開放時間回錯誤且不寫入(seeded, clean_engine, capsys, hour, minute):
    members = _count(clean_engine, "member")
    assert main(["seed-full-gym"], seeded, _at(hour, minute)) == 1
    assert "開放時間" in capsys.readouterr().err
    assert _count(clean_engine, "member") == members
    assert _count(clean_engine, "entry") == 0 and _count(clean_engine, "member_ticket") == 0


def test_seed_full_gym_開放時間邊界06_00可執行(seeded, clean_engine):
    assert main(["seed-full-gym"], seeded, _at(6, 0)) == 0
    assert _inside(clean_engine) == 59


def test_seed_full_gym_沒有健身房回錯誤且不寫入(clean_engine, test_database_url, capsys):
    assert main(["seed-full-gym"], _settings(test_database_url), _at(10)) == 1
    assert "seed-demo" in capsys.readouterr().err
    assert _count(clean_engine, "member") == 0


def test_seed_full_gym_production_拒絕(clean_engine, test_database_url, capsys):
    assert main(["seed-full-gym"], _settings(test_database_url, env="production"), _at(10)) == 1
    assert "production" in capsys.readouterr().err
    assert _count(clean_engine, "member") == 0


def test_seed_full_gym_連不上api回明確錯誤(seeded, clean_engine, capsys):
    assert main(["seed-full-gym", "--api-url", "http://127.0.0.1:1"], seeded) == 1
    assert "連不上 api" in capsys.readouterr().err
    assert _inside(clean_engine) == 0


def _serve(status, body):
    """起一個只回固定內容的本機 HTTP 伺服器，模擬 api 的 /api/dev/clock。"""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_seed_full_gym_從api讀dev時鐘(seeded, clean_engine):
    srv = _serve(200, '{"now": "2026-11-05T10:00:00+08:00"}')
    try:
        assert main(["seed-full-gym", "--api-url", f"http://127.0.0.1:{srv.server_port}"], seeded) == 0
    finally:
        srv.shutdown()
        srv.server_close()  # 釋放 socket
    with clean_engine.connect() as c:
        assert c.execute(text("SELECT DISTINCT entry_at FROM entry")).scalar_one() == datetime(2026, 11, 5, 10, 0, tzinfo=_TAIPEI)


def test_seed_full_gym_dev時鐘早於開放時間時不寫入(seeded, clean_engine, capsys):
    srv = _serve(200, '{"now": "2026-11-05T05:00:00+08:00"}')
    try:
        assert main(["seed-full-gym", "--api-url", f"http://127.0.0.1:{srv.server_port}"], seeded) == 1
    finally:
        srv.shutdown()
        srv.server_close()  # 釋放 socket
    assert "開放時間" in capsys.readouterr().err and _count(clean_engine, "entry") == 0


def test_seed_full_gym_api回404時改用系統時間(seeded, clean_engine, monkeypatch):
    import sys

    monkeypatch.setattr(sys.modules["app.cli.main"], "SystemClock", lambda: _at(10))  # 系統時間以固定值代替，避免依賴現在幾點
    srv = _serve(404, "{}")
    try:
        assert main(["seed-full-gym", "--api-url", f"http://127.0.0.1:{srv.server_port}"], seeded) == 0
    finally:
        srv.shutdown()
        srv.server_close()  # 釋放 socket
    assert _inside(clean_engine) == 59

@pytest.mark.parametrize("status", [500, 403])
def test_seed_full_gym_api回非404錯誤時明確失敗不改用系統時間(seeded, clean_engine, capsys, monkeypatch, status):
    import sys

    monkeypatch.setattr(sys.modules["app.cli.main"], "SystemClock", lambda: _at(10))  # 若誤退回系統時間，會成功寫入 59 人
    srv = _serve(status, "{}")
    try:
        assert main(["seed-full-gym", "--api-url", f"http://127.0.0.1:{srv.server_port}"], seeded) == 1
    finally:
        srv.shutdown()
        srv.server_close()  # 釋放 socket
    assert "讀取 api 時鐘失敗" in capsys.readouterr().err
    assert _count(clean_engine, "entry") == 0


# ---- seed-flow-c（Story 10.3）----

def _flow_c_at(day=5, hour=10, minute=0):
    return FixedClock(datetime(2026, 11, day, hour, minute, tzinfo=_TAIPEI))


def _rows(engine, sql):
    with engine.connect() as c:
        return c.execute(text(sql)).all()


def test_seed_flow_c_建立課程_報名_付款_違規(seeded, clean_engine, capsys):
    assert main(["seed-flow-c"], seeded, _flow_c_at()) == 0
    out = capsys.readouterr().out
    assert "沒有入場紀錄" in out and "付款紀錄" in out
    s1 = _rows(
        clean_engine,
        "SELECT id, start_at, status FROM course_session "
        "WHERE course_id = (SELECT id FROM course WHERE name = '晨間瑜伽') ORDER BY start_at",
    )
    assert len(s1) == 3 and s1[2].start_at == datetime(2026, 11, 7, 14, 0, tzinfo=_TAIPEI)
    course = _rows(clean_engine, "SELECT name, seat_limit, price, status FROM course WHERE name = '晨間瑜伽'")
    assert [tuple(r) for r in course] == [("晨間瑜伽", 2, 500, "active")]
    # S1：A、D enrolled 且有付款 500；C 沒有報名也沒付款
    enrolled = _rows(
        clean_engine,
        "SELECT m.email, e.status, e.amount_payable FROM enrollment e JOIN member m ON m.id = e.member_id "
        "WHERE e.session_id = (SELECT max(id) FROM course_session WHERE start_at > '2026-11-06' "
        "AND course_id = (SELECT id FROM course WHERE name = '晨間瑜伽')) ORDER BY m.email",
    )
    assert [tuple(r) for r in enrolled] == [
        ("demo.flowc.a@example.com", "enrolled", 500), ("demo.flowc.d@example.com", "enrolled", 500),
    ]
    pays = _rows(
        clean_engine,
        "SELECT m.email, p.source_type, p.amount, p.type, p.method FROM payment p JOIN member m ON m.id = p.member_id "
        "ORDER BY m.email, p.source_type",
    )
    assert [tuple(r) for r in pays] == [
        ("demo.flowc.a@example.com", "enrollment", 500, "payment", "online_sim"),
        ("demo.flowc.d@example.com", "enrollment", 500, "payment", "online_sim"),
        ("demo.flowc.d@example.com", "member_ticket", 1000, "payment", "online_sim"),
        ("demo.flowc.e@example.com", "member_ticket", 1000, "payment", "online_sim"),
    ]
    assert _rows(clean_engine, "SELECT 1 FROM member m JOIN payment p ON p.member_id = m.id WHERE m.email = 'demo.flowc.c@example.com'") == []
    # D：過去兩場 absent（無付款）→ 2 點未撤銷、無停權；兩筆都有站內通知
    past = _rows(clean_engine, "SELECT status, amount_payable FROM enrollment WHERE amount_payable IS NULL")
    assert [tuple(r) for r in past] == [("absent", None), ("absent", None)]
    assert _count(clean_engine, "violation") == 2 and _count(clean_engine, "suspension") == 0
    assert _rows(clean_engine, "SELECT 1 FROM violation WHERE revoked_at IS NOT NULL") == []
    notes = _rows(
        clean_engine,
        "SELECT n.event_type FROM notification n JOIN member m ON m.id = n.member_id WHERE m.email = 'demo.flowc.d@example.com'",
    )
    assert [r[0] for r in notes] == ["violation_recorded", "violation_recorded"]


def test_seed_flow_c_E的計次卡剩5次且無入場紀錄(seeded, clean_engine):
    assert main(["seed-flow-c"], seeded, _flow_c_at()) == 0
    rows = _rows(
        clean_engine,
        "SELECT mt.total_uses, mt.remaining_uses, mt.amount_payable, mt.status FROM member_ticket mt "
        "JOIN member m ON m.id = mt.member_id WHERE m.email = 'demo.flowc.e@example.com'",
    )
    assert [tuple(r) for r in rows] == [(10, 5, 1000, "active")]
    assert _count(clean_engine, "entry") == 0
    # D 的卡未被動過（剩 10 次，可入場）
    d = _rows(
        clean_engine,
        "SELECT mt.remaining_uses FROM member_ticket mt JOIN member m ON m.id = mt.member_id WHERE m.email = 'demo.flowc.d@example.com'",
    )
    assert [tuple(r) for r in d] == [(10,)]


def test_seed_flow_c_重複執行不變(seeded, clean_engine, capsys):
    assert main(["seed-flow-c"], seeded, _flow_c_at()) == 0
    tables = ("member", "course", "course_session", "enrollment", "payment", "member_ticket", "violation", "notification")
    before = [_count(clean_engine, t) for t in tables]
    capsys.readouterr()
    assert main(["seed-flow-c"], seeded, _flow_c_at(5, 10, 30)) == 0
    out = capsys.readouterr().out
    assert "已就緒" in out and "已存在" in out
    assert before == [_count(clean_engine, t) for t in tables]


@pytest.mark.parametrize("clock", [_flow_c_at(4, 23, 59), _flow_c_at(6, 0, 0), _flow_c_at(7, 10)])
def test_seed_flow_c_日期不對回錯誤且不寫入(seeded, clean_engine, capsys, clock):
    before = _count(clean_engine, "member")
    assert main(["seed-flow-c"], seeded, clock) == 1
    assert "2026-11-05" in capsys.readouterr().err
    assert _count(clean_engine, "member") == before and _count(clean_engine, "course") == 4  # 只有 seed-demo 的 4 門
    assert _count(clean_engine, "payment") == 0


def test_seed_flow_c_沒有示範資料回錯誤且不寫入(clean_engine, test_database_url, capsys):
    assert main(["seed-flow-c"], _settings(test_database_url), _flow_c_at()) == 1
    assert "seed-demo" in capsys.readouterr().err
    assert _count(clean_engine, "member") == 0 and _count(clean_engine, "course") == 0


def test_seed_flow_c_production_拒絕(seeded, clean_engine, capsys):
    before = _count(clean_engine, "member")
    assert main(["seed-flow-c"], _settings(seeded.database_url, env="production"), _flow_c_at()) == 1
    assert "production" in capsys.readouterr().err
    assert _count(clean_engine, "member") == before and _count(clean_engine, "course") == 4


def test_seed_flow_c_連不上api回明確錯誤(seeded, clean_engine, capsys):
    assert main(["seed-flow-c", "--api-url", "http://127.0.0.1:1"], seeded) == 1
    assert "連不上 api" in capsys.readouterr().err
    assert _count(clean_engine, "course") == 4


def test_seed_flow_c_從api讀dev時鐘(seeded, clean_engine):
    srv = _serve(200, '{"now": "2026-11-05T10:00:00+08:00"}')
    try:
        assert main(["seed-flow-c", "--api-url", f"http://127.0.0.1:{srv.server_port}"], seeded) == 0
    finally:
        srv.shutdown()
        srv.server_close()
    assert _count(clean_engine, "course") == 5  # seed-demo 的 4 門＋流程 C 的 1 門


def test_seed_flow_c_不改既有示範資料(seeded, clean_engine):
    tables = ("staff", "venue", "ticket_type", "price_rule")
    before = [_count(clean_engine, t) for t in tables]
    with clean_engine.connect() as c:
        members_before = c.execute(text("SELECT email FROM member ORDER BY email")).scalars().all()
    assert main(["seed-flow-c"], seeded, _flow_c_at()) == 0
    assert before == [_count(clean_engine, t) for t in tables]
    with clean_engine.connect() as c:
        members_after = c.execute(text("SELECT email FROM member ORDER BY email")).scalars().all()
    assert set(members_before) <= set(members_after) and len(members_after) == len(members_before) + 4


def test_seed_flow_c_已有同名課程但示範會員不存在_回錯誤且不寫入(seeded, clean_engine, capsys):
    with clean_engine.begin() as c:  # 模擬手動建過同名課程（沒有 seed-flow-c 的會員）
        c.execute(text(
            "INSERT INTO course (name, coach_id, classroom_id, seat_limit, price, status, created_at) "
            "SELECT '晨間瑜伽', (SELECT id FROM staff WHERE username = 'demo_coach'), "
            "(SELECT id FROM venue WHERE name = '瑜伽教室'), 2, 500, 'active', now()"
        ))
    before = {t: _count(clean_engine, t) for t in ("member", "course", "course_session", "payment", "violation")}
    assert main(["seed-flow-c"], seeded, _flow_c_at()) == 1
    err = capsys.readouterr().err
    assert "同名課程" in err and "乾淨資料庫" in err
    assert before == {t: _count(clean_engine, t) for t in before}


# ---- seed-demo 的示範教練與課程 ----

def _seed_at(engine, now):
    """以固定時鐘執行全部 seed（seed-demo 指令本身只用系統時間，要控制日期需直接呼叫）。"""
    from app.cli.seed import run_seeds
    from app.platform.uow import open_uow

    with open_uow(engine, FixedClock(now)) as uow:
        run_seeds(uow)


_NOW = datetime(2026, 11, 23, 10, 0, tzinfo=_TAIPEI)  # 週一；每門課取隔天（週二 11-24）起第一個符合的日子

# 登入頁示範帳號清單（frontend LoginPage.tsx 的 DEMO_ACCOUNTS）必須與此同步；前端測試有同一份清單。
# 沒有測試比對前後端兩份清單彼此：改 seed.py 的帳號時，seed.py、LoginPage.tsx（含 LoginPage.test.tsx 的 EXPECTED）、本清單三處要一起改
LOGIN_PAGE_STAFF_ACCOUNTS = {
    "demo_front_desk", "demo_coach", "demo_coach_wang", "demo_coach_chen", "demo_coach_lin", "demo_ops", "demo_admin",
}
LOGIN_PAGE_MEMBER_ACCOUNTS = {"demo.member@example.com", "demo.senior@example.com"}


def test_seed_demo_登入頁示範帳號都存在且密碼為_Demo1234(clean_engine, test_database_url):
    from app.platform.auth import verify_password

    assert main(["seed-demo"], _settings(test_database_url)) == 0
    with clean_engine.connect() as c:
        staff = {r.username: r for r in c.execute(text("SELECT username, role, status, password_hash FROM staff"))}
        member = {r.email: r for r in c.execute(text("SELECT email, category, password_hash FROM member"))}
    assert set(staff) == LOGIN_PAGE_STAFF_ACCOUNTS
    assert set(member) == LOGIN_PAGE_MEMBER_ACCOUNTS
    assert all(r.status == "active" and verify_password("Demo1234", r.password_hash) for r in staff.values())
    assert all(verify_password("Demo1234", r.password_hash) for r in member.values())
    assert {u: r.role for u, r in staff.items() if "coach" in u} == dict.fromkeys(
        ["demo_coach", "demo_coach_wang", "demo_coach_chen", "demo_coach_lin"], "coach")
    assert member["demo.senior@example.com"].category == "senior"
    with clean_engine.connect() as c:
        names = dict(c.execute(text("SELECT username, name FROM staff WHERE username LIKE 'demo_coach_%'")).all())
    assert names == {"demo_coach_wang": "王教練", "demo_coach_chen": "陳教練", "demo_coach_lin": "林教練"}


def test_seed_demo_四門課程與場次(clean_engine):
    _seed_at(clean_engine, _NOW)
    courses = _rows(
        clean_engine,
        "SELECT c.name, v.name, s.username, c.seat_limit, c.price, c.description, c.status "
        "FROM course c JOIN venue v ON v.id = c.classroom_id JOIN staff s ON s.id = c.coach_id ORDER BY c.id",
    )
    assert [tuple(r) for r in courses] == [
        ("晨間流動瑜伽", "瑜伽教室", "demo_coach_wang", 15, 200, "從呼吸與伸展開始，適合初學者。", "active"),
        ("皮拉提斯核心訓練", "瑜伽教室", "demo_coach_chen", 12, 250, "強化核心與姿勢穩定。", "active"),
        ("有氧舞蹈", "瑜伽教室", "demo_coach_chen", 20, 180, "跟著音樂動起來，輕鬆流汗。", "active"),
        ("飛輪燃脂", "飛輪教室", "demo_coach_lin", 20, 250, "高強度間歇訓練，搭配音樂節奏。", "active"),
    ]
    rows = _rows(
        clean_engine,
        "SELECT c.name, s.session_date, s.start_at, s.end_at, s.status FROM course_session s "
        "JOIN course c ON c.id = s.course_id ORDER BY c.id, s.start_at",
    )
    expect = [  # 每門只排一堂：隔天起第一個符合每週時段的日子（台北時間）
        ("晨間流動瑜伽", date(2026, 11, 24), (8, 0), (9, 0)),  # 週二
        ("皮拉提斯核心訓練", date(2026, 11, 28), (10, 0), (11, 0)),  # 週六
        ("有氧舞蹈", date(2026, 11, 25), (19, 0), (20, 0)),  # 週三（週一 11-23 是當天，不算）
        ("飛輪燃脂", date(2026, 11, 25), (19, 30), (20, 30)),
    ]
    assert len(rows) == len(expect)
    for r, (name, day, st, en) in zip(rows, expect):
        local_start, local_end = r.start_at.astimezone(_TAIPEI), r.end_at.astimezone(_TAIPEI)
        assert r.name == name and r.session_date == day and local_start.date() == day, name
        assert (local_start.hour, local_start.minute) == st and (local_end.hour, local_end.minute) == en
        assert r.status == "open"


def test_seed_demo_課程冪等_再跑不重複也不補場次(clean_engine):
    _seed_at(clean_engine, _NOW)
    before = [_count(clean_engine, t) for t in ("course", "course_session", "staff")]
    assert before == [4, 4, 7]
    _seed_at(clean_engine, _NOW + timedelta(days=14))  # 兩週後再跑：整門跳過，不補新場次
    assert before == [_count(clean_engine, t) for t in ("course", "course_session", "staff")]


def _assert_no_overlap_and_inside_hours(engine):
    # 同教室、同教練的 open 場次不可重疊（DB 的 EXCLUDE 也會擋，這裡獨立再驗一次）
    for col in ("classroom_id", "coach_id"):
        n = _rows(
            engine,
            f"SELECT 1 FROM course_session a JOIN course_session b ON a.{col} = b.{col} AND a.id < b.id "
            "AND a.status = 'open' AND b.status = 'open' AND a.start_at < b.end_at AND b.start_at < a.end_at",
        )
        assert n == [], col
    # 台北時間的場次起訖落在教室開放時間內
    outside = _rows(
        engine,
        "SELECT 1 FROM course_session s JOIN venue v ON v.id = s.classroom_id WHERE "
        "(s.start_at AT TIME ZONE 'Asia/Taipei')::time < v.open_time OR "
        "(s.end_at AT TIME ZONE 'Asia/Taipei')::time > v.close_time OR "
        "(s.start_at AT TIME ZONE 'Asia/Taipei')::date <> (s.end_at AT TIME ZONE 'Asia/Taipei')::date",
    )
    assert outside == []


def test_seed_demo_場次不重疊且在教室開放時間內(clean_engine):
    _seed_at(clean_engine, _NOW)
    assert _count(clean_engine, "course_session") == 4
    _assert_no_overlap_and_inside_hours(clean_engine)


def test_seed_demo_不與流程C衝突(clean_engine, test_database_url):
    # 流程 C 的日期是 2026-11-05；在同一天先跑 seed-demo，場次涵蓋流程 C 的 S1（11-07 週六 14:00，瑜伽教室、demo_coach）
    s = _settings(test_database_url)
    _seed_at(clean_engine, _flow_c_at().now())
    assert main(["seed-flow-c"], s, _flow_c_at()) == 0
    assert _count(clean_engine, "course") == 5
    # 流程 C 的場次與 seed-demo 的場次同在瑜伽教室，且確實同一天有場次（11-07 皮拉提斯 10:00），仍不重疊
    same_day = _rows(
        clean_engine,
        "SELECT c.name FROM course_session s JOIN course c ON c.id = s.course_id WHERE s.session_date = '2026-11-07' ORDER BY s.start_at",
    )
    assert [r[0] for r in same_day] == ["皮拉提斯核心訓練", "晨間瑜伽"]
    _assert_no_overlap_and_inside_hours(clean_engine)


def test_seed_demo_場次日期以台北時間計算_凌晨也從隔天起算(clean_engine):
    # 台北 11-23 00:30 ＝ UTC 11-22 16:30：若誤用 UTC 日期，會從 11-23（台北當天）起算
    _seed_at(clean_engine, datetime(2026, 11, 23, 0, 30, tzinfo=_TAIPEI))
    rows = _rows(
        clean_engine,
        "SELECT c.name, s.session_date FROM course_session s JOIN course c ON c.id = s.course_id ORDER BY c.id",
    )
    assert [(r.name, r.session_date) for r in rows] == [
        ("晨間流動瑜伽", date(2026, 11, 24)),  # 週二
        ("皮拉提斯核心訓練", date(2026, 11, 28)),  # 週六
        ("有氧舞蹈", date(2026, 11, 25)),  # 週三（週一 11-23 是台北當天，不算）
        ("飛輪燃脂", date(2026, 11, 25)),
    ]


def test_seed_demo_教室不存在時略過該門課並警告(clean_engine, capsys):
    from app.platform.uow import open_uow
    from app.cli.seed import run_seeds

    # 先跑完一次，再把飛輪教室改成預約制（demo-venues 以名稱判斷，改名會被重建；課程 seed 只認 usage_mode='course'），讓它找不到教室
    _seed_at(clean_engine, _NOW)
    with clean_engine.begin() as c:
        c.execute(text("DELETE FROM course_session WHERE course_id = (SELECT id FROM course WHERE name = '飛輪燃脂')"))
        c.execute(text("DELETE FROM course WHERE name = '飛輪燃脂'"))
        c.execute(text("UPDATE venue SET usage_mode = 'reservation' WHERE name = '飛輪教室'"))
    capsys.readouterr()
    with open_uow(clean_engine, FixedClock(_NOW)) as uow:
        run_seeds(uow)
    err = capsys.readouterr().err
    assert "飛輪燃脂" in err and "教室" in err and "飛輪教室" in err
    assert _rows(clean_engine, "SELECT 1 FROM course WHERE name = '飛輪燃脂'") == []
    assert _count(clean_engine, "course") == 3 and _count(clean_engine, "course_session") == 3  # 其他課正常、不重複


def test_seed_demo_教練不存在時略過該門課並警告(clean_engine, capsys):
    from app.platform.uow import open_uow
    from app.cli.seed import run_seeds

    _seed_at(clean_engine, _NOW)
    with clean_engine.begin() as c:
        c.execute(text("DELETE FROM course_session WHERE course_id = (SELECT id FROM course WHERE name = '飛輪燃脂')"))
        c.execute(text("DELETE FROM course WHERE name = '飛輪燃脂'"))
        c.execute(text("UPDATE staff SET status = 'disabled' WHERE username = 'demo_coach_lin'"))
    capsys.readouterr()
    with open_uow(clean_engine, FixedClock(_NOW)) as uow:
        run_seeds(uow)
    err = capsys.readouterr().err
    assert "飛輪燃脂" in err and "教練" in err and "demo_coach_lin" in err
    assert _rows(clean_engine, "SELECT 1 FROM course WHERE name = '飛輪燃脂'") == []
    assert _count(clean_engine, "course") == 3
