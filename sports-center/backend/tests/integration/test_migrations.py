import pytest
from alembic import command
from sqlalchemy import inspect, text

from tests.conftest import alembic_config

pytestmark = pytest.mark.integration


def _has_btree_gist(engine) -> bool:
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1 FROM pg_extension WHERE extname='btree_gist'")).first() is not None


def test_upgrade_downgrade_upgrade_roundtrip(migrated_engine, test_database_url):
    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "base")
        # downgrade 後無殘留物件
        assert set(inspect(migrated_engine).get_table_names()) <= {"alembic_version"}
        assert not _has_btree_gist(migrated_engine)
        command.upgrade(cfg, "head")
        assert _has_btree_gist(migrated_engine)
    finally:
        command.upgrade(cfg, "head")  # 無論成敗都回到 head，避免影響其他測試


def test_btree_gist_installed(migrated_engine):
    assert _has_btree_gist(migrated_engine)


def test_0016_violation_suspension_約束(migrated_engine):
    """Story 7.1：撤銷欄位一致（兩個方向）、來源與原因列舉、同來源未撤銷唯一、revoked_by 外鍵、停權日期順序。"""
    from sqlalchemy.exc import IntegrityError

    from tests.conftest import truncate_business_tables

    assert {"violation", "suspension"} <= set(inspect(migrated_engine).get_table_names())
    truncate_business_tables(migrated_engine)
    with migrated_engine.begin() as c:
        m = c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) VALUES ('m','2000-01-02','0911111111','mig@x.com','h','general') RETURNING id")).scalar_one()
        s = c.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('fd','front_desk','0900000000','mig_fd','h') RETURNING id")).scalar_one()

    def ins(sid=1, st="reservation", reason="no_show", revoked=False, why=None, by=None, at_now=False):
        with migrated_engine.begin() as c:
            c.execute(
                text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at,revoked,revoke_reason,revoked_by,revoked_at) "
                     "VALUES (:m,:st,:sid,:r,now(),:rv,:why,:by,CASE WHEN :at THEN now() END)"),
                {"m": m, "st": st, "sid": sid, "r": reason, "rv": revoked, "why": why, "by": by, "at": at_now},
            )

    try:
        ins()
        with pytest.raises(IntegrityError):  # 同來源未撤銷唯一
            ins()
        ins(st="enrollment", reason="absent")  # 課程缺席已預留
        with pytest.raises(IntegrityError):
            ins(sid=9, st="other")
        with pytest.raises(IntegrityError):
            ins(sid=9, reason="late")
        with pytest.raises(IntegrityError):  # 未撤銷卻有撤銷原因
            ins(sid=2, why="x")
        with pytest.raises(IntegrityError):  # 已撤銷卻缺欄位
            ins(sid=3, revoked=True)
        with pytest.raises(IntegrityError):  # 未撤銷卻有 revoked_by
            ins(sid=5, by=s)
        with pytest.raises(IntegrityError):  # 未撤銷卻有 revoked_at
            ins(sid=6, at_now=True)
        with pytest.raises(IntegrityError):  # 已撤銷但缺 revoke_reason
            ins(sid=7, revoked=True, by=s, at_now=True)
        with pytest.raises(IntegrityError):  # 已撤銷但缺 revoked_by
            ins(sid=8, revoked=True, why="x", at_now=True)
        with pytest.raises(IntegrityError):  # 已撤銷但缺 revoked_at
            ins(sid=10, revoked=True, why="x", by=s)
        with pytest.raises(IntegrityError):  # revoked_by 須為存在的 staff
            ins(sid=4, revoked=True, why="x", by=999999, at_now=True)
        with migrated_engine.begin() as c:  # 撤銷三欄皆有值才可
            c.execute(text("UPDATE violation SET revoked=true, revoke_reason='申訴成立', revoked_by=:s, revoked_at=now() WHERE source_type='reservation' AND source_id=1"), {"s": s})
        ins()  # 舊的已撤銷，partial unique 不阻擋
        with pytest.raises(IntegrityError):  # suspension 結束日不得早於開始日
            with migrated_engine.begin() as c:
                c.execute(text("INSERT INTO suspension(member_id,start_date,end_date,created_at) VALUES (:m,'2026-11-10','2026-11-09',now())"), {"m": m})
    finally:
        truncate_business_tables(migrated_engine)


def _seed_for_0017(engine):
    from tests.conftest import truncate_business_tables

    truncate_business_tables(engine)
    with engine.begin() as c:
        ms = [
            c.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash,category) VALUES (:n,'2000-01-02',:p,:e,'h','general') RETURNING id"),
                      {"n": f"m{i}", "p": f"091111111{i}", "e": f"mig17-{i}@x.com"}).scalar_one()
            for i in range(2)
        ]
    return ms


def test_0017_回填trigger_violation_id_往返(migrated_engine, test_database_url):
    """降到 0016 造資料（同時間多筆違規、兩次停權、另一位會員），升回 0017：回填取 created_at ≤ 停權 created_at 的最大違規 id；
    欄位 NOT NULL、有外鍵；downgrade 後欄位消失。"""
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0016")
        assert "trigger_violation_id" not in {c["name"] for c in inspect(migrated_engine).get_columns("suspension")}
        m0, m1 = _seed_for_0017(migrated_engine)
        ids = {}
        with migrated_engine.begin() as c:
            def v(m, sid, at):
                return c.execute(
                    text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',:s,'no_show',:at) RETURNING id"),
                    {"m": m, "s": sid, "at": at},
                ).scalar_one()
            a = [v(m0, 1, "2026-11-01 10:00+08"), v(m0, 2, "2026-11-01 10:00+08"), v(m0, 3, "2026-11-01 10:00+08")]  # 同一時間三筆
            other = v(m1, 4, "2026-11-01 10:00+08")  # 他人的違規 id 更大，不得被誤選
            b = [v(m0, 5, "2026-12-10 09:00+08"), v(m0, 6, "2026-12-10 09:00+08"), v(m0, 7, "2026-12-10 09:00+08"), v(m0, 8, "2026-12-20 09:00+08")]
            for m, s, e, at in [(m0, "2026-11-01", "2026-11-30", "2026-11-01 10:00+08"), (m0, "2026-12-10", "2027-01-08", "2026-12-10 09:00+08")]:
                c.execute(text("INSERT INTO suspension(member_id,start_date,end_date,created_at) VALUES (:m,:s,:e,:at)"), {"m": m, "s": s, "e": e, "at": at})
            ids.update(a=a, b=b, other=other)
        command.upgrade(cfg, "0017")
        col = {c["name"]: c for c in inspect(migrated_engine).get_columns("suspension")}["trigger_violation_id"]
        assert col["nullable"] is False
        with migrated_engine.connect() as c:
            got = [r[0] for r in c.execute(text("SELECT trigger_violation_id FROM suspension ORDER BY id"))]
        # 同一時間的多筆取最大 id；他人的違規（id 較大）不入選
        assert got == [max(ids["a"]), max(ids["b"][:3])]
        assert ids["other"] > max(ids["a"]) and got[0] != ids["other"]
        from sqlalchemy.exc import IntegrityError

        with pytest.raises(IntegrityError):  # 外鍵：須為存在的違規
            with migrated_engine.begin() as c:
                c.execute(text("INSERT INTO suspension(member_id,start_date,end_date,created_at,trigger_violation_id) VALUES (:m,'2026-11-01','2026-11-30',now(),999999)"), {"m": m0})
        command.downgrade(cfg, "0016")
        assert "trigger_violation_id" not in {c["name"] for c in inspect(migrated_engine).get_columns("suspension")}
    finally:
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def test_0017_找不到可回填的違規時中止_不刪資料(migrated_engine, test_database_url):
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0016")
        (m0, _m1) = _seed_for_0017(migrated_engine)
        with migrated_engine.begin() as c:
            c.execute(text("INSERT INTO suspension(member_id,start_date,end_date,created_at) VALUES (:m,'2026-11-01','2026-11-30',now())"), {"m": m0})
        with pytest.raises(RuntimeError, match="找不到可回填"):
            command.upgrade(cfg, "0017")
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM suspension")).scalar_one() == 1
    finally:
        truncate_business_tables(migrated_engine)
        command.upgrade(cfg, "head")
