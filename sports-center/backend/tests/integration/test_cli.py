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
    assert _count(clean_engine, "staff") == 4
    assert _count(clean_engine, "member") == 1
    with clean_engine.connect() as c:
        roles = {r[0] for r in c.execute(text("SELECT role FROM staff"))}
    assert roles == {"front_desk", "coach", "ops_manager", "sys_admin"}


def test_seed_demo_略過已存在的帳號(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["create-admin", "--username", "demo_admin", "--name", "X", "--password", "Admin1234"], s) == 0
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "staff") == 4
    assert _count(clean_engine, "member") == 1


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
    assert set(staff) == {"demo_front_desk", "demo_coach", "demo_ops", "demo_admin"}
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
    assert _count(clean_engine, "staff") == 5
    assert seed.seed_names()[0] == "staff-and-member"


def test_seed_demo_示範場地涵蓋三種使用方式且冪等(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "venue") == 6
    with clean_engine.connect() as c:
        names = {r[0] for r in c.execute(text("SELECT name FROM venue"))}
        modes = {r[0] for r in c.execute(text("SELECT usage_mode FROM venue"))}
        statuses = {r[0] for r in c.execute(text("SELECT status FROM venue"))}
    assert {"羽球場A", "羽球場B"} <= names
    assert modes == {"reservation", "entry", "course"} and statuses == {"open"}


def test_seed_demo_示範票種三筆且冪等_改過的價格不被覆蓋(clean_engine, test_database_url):
    s = _settings(test_database_url)
    assert main(["seed-demo"], s) == 0
    with clean_engine.begin() as c:
        c.execute(text("UPDATE ticket_type SET price = 1234 WHERE name = '泳池月票'"))
    assert main(["seed-demo"], s) == 0
    assert _count(clean_engine, "ticket_type") == 3
    with clean_engine.connect() as c:
        rows = {r[0]: r[1:] for r in c.execute(text(
            "SELECT t.name, v.name, t.kind, t.uses, t.valid_days, t.price FROM ticket_type t JOIN venue v ON v.id = t.venue_id"))}
    assert rows["健身房單次票"] == ("健身房", "single", None, 1, 150)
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
    assert _count(clean_engine, "venue") == 6
