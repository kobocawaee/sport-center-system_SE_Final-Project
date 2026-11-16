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
