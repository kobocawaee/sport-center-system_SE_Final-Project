import pytest
from alembic import command
from sqlalchemy import inspect, text

from tests.conftest import alembic_config
from tests.integration.test_courses import env  # noqa: F401  env 為 fixture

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


def _seed_violations_and_suspensions(engine, m, groups, suspensions):
    """groups：[(created_at, 筆數)]，依序寫入（id 遞增）；suspensions：[(start, end, created_at)]。回傳違規 id 清單。"""
    ids = []
    with engine.begin() as c:
        n = 0
        for at, count in groups:
            for _ in range(count):
                n += 1
                ids.append(c.execute(
                    text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',:s,'no_show',:at) RETURNING id"),
                    {"m": m, "s": n, "at": at},
                ).scalar_one())
        for s, e, at in suspensions:
            c.execute(text("INSERT INTO suspension(member_id,start_date,end_date,created_at) VALUES (:m,:s,:e,:at)"), {"m": m, "s": s, "e": e, "at": at})
    return ids


def test_0017_同一時間五筆違規_第三筆觸發停權_回填第三筆不是第五筆(migrated_engine, test_database_url):
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0016")
        m0, _m1 = _seed_for_0017(migrated_engine)
        ids = _seed_violations_and_suspensions(
            migrated_engine, m0, [("2026-11-01 10:00+08", 5)], [("2026-11-01", "2026-11-30", "2026-11-01 10:00+08")]
        )
        command.upgrade(cfg, "0017")
        with migrated_engine.connect() as c:
            got = c.execute(text("SELECT trigger_violation_id FROM suspension")).scalar_one()
        assert got == ids[2]  # 第 3 筆；取最大 id 會是 ids[4]
    finally:
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def test_0017_兩次停權_依停權順序逐一回填(migrated_engine, test_database_url):
    """第一次停權前有 5 筆同刻違規（第 3 筆觸發）；第二次停權的觸發＝第一次觸發之後的第 3 筆（即第 6 筆），
    即使第 4、5 筆（同刻、在第一次停權之後）也算在內，且第 7、8 筆與停權同刻也不被誤選。另一位會員的 id 不干擾。"""
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0016")
        m0, m1 = _seed_for_0017(migrated_engine)
        with migrated_engine.begin() as c:
            other = c.execute(
                text("INSERT INTO violation(member_id,source_type,source_id,reason,created_at) VALUES (:m,'reservation',99,'no_show','2026-11-01 10:00+08') RETURNING id"),
                {"m": m1},
            ).scalar_one()
        ids = _seed_violations_and_suspensions(
            migrated_engine, m0, [("2026-11-01 10:00+08", 5), ("2026-12-10 09:00+08", 3)],
            [("2026-11-01", "2026-11-30", "2026-11-01 10:00+08"), ("2026-12-10", "2027-01-08", "2026-12-10 09:00+08")],
        )
        command.upgrade(cfg, "0017")
        with migrated_engine.connect() as c:
            got = [r[0] for r in c.execute(text("SELECT trigger_violation_id FROM suspension ORDER BY id"))]
        assert got == [ids[2], ids[5]]  # 取最大 id 會是 [ids[4], ids[7]]
        assert other not in got
    finally:
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def test_0017_找不到第N筆時退回_created_at_最大id(migrated_engine, test_database_url):
    """門檻被改成比違規數大（找不到第 N 筆）時，退回「created_at ≤ 停權時間的最大 id」，不中止。"""
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0016")
        m0, _m1 = _seed_for_0017(migrated_engine)
        ids = _seed_violations_and_suspensions(
            migrated_engine, m0, [("2026-11-01 10:00+08", 5)], [("2026-11-01", "2026-11-30", "2026-11-01 10:00+08")]
        )
        with migrated_engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='10' WHERE param_key='suspension_threshold'"))
        command.upgrade(cfg, "0017")
        with migrated_engine.connect() as c:
            got = c.execute(text("SELECT trigger_violation_id FROM suspension")).scalar_one()
        assert got == ids[4]
    finally:
        with migrated_engine.begin() as c:
            c.execute(text("UPDATE rule_parameter SET param_value='3' WHERE param_key='suspension_threshold'"))
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def _backfill_0017(migrated_engine, test_database_url, groups, suspensions):
    """降到 0016 造資料（單一會員）、升回 0017，回傳 (違規 id 清單, 各停權回填的 trigger_violation_id)。"""
    cfg = alembic_config(test_database_url)
    command.downgrade(cfg, "0016")
    m0, _m1 = _seed_for_0017(migrated_engine)
    ids = _seed_violations_and_suspensions(migrated_engine, m0, groups, suspensions)
    command.upgrade(cfg, "0017")
    with migrated_engine.connect() as c:
        got = [r[0] for r in c.execute(text("SELECT trigger_violation_id FROM suspension ORDER BY id"))]
    return ids, got


def test_0017_停權中再記點不觸發_期滿後下一次記點才觸發_回填到v7不是v6(migrated_engine, test_database_url):
    """v1～v3 觸發第一次停權；停權中又記 v4～v6（時間各不同，不觸發）；期滿後記 v7 才觸發第二次停權。
    「上一次觸發之後的第 N 筆」會落在 v6（錯）；以「與停權同一交易、created_at 相同」的違規為候選才是 v7。"""
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        ids, got = _backfill_0017(
            migrated_engine, test_database_url,
            [("2026-11-01 10:00+08", 3), ("2026-11-10 10:00+08", 1), ("2026-11-15 10:00+08", 1), ("2026-11-20 10:00+08", 1), ("2026-12-10 09:00+08", 1)],
            [("2026-11-01", "2026-11-30", "2026-11-01 10:00+08"), ("2026-12-10", "2027-01-08", "2026-12-10 09:00+08")],
        )
        assert got == [ids[2], ids[6]]  # v3、v7；第 N 筆寫法會得到 v6
    finally:
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def test_0017_停權中累積三筆_期滿後同一次排程記v7_v8_v7觸發(migrated_engine, test_database_url):
    from tests.conftest import truncate_business_tables

    cfg = alembic_config(test_database_url)
    try:
        ids, got = _backfill_0017(
            migrated_engine, test_database_url,
            [("2026-11-01 10:00+08", 3), ("2026-11-10 10:00+08", 1), ("2026-11-15 10:00+08", 1), ("2026-11-20 10:00+08", 1), ("2026-12-10 09:00+08", 2)],
            [("2026-11-01", "2026-11-30", "2026-11-01 10:00+08"), ("2026-12-10", "2027-01-08", "2026-12-10 09:00+08")],
        )
        # 停權前點數已足夠（停權中累積的 v4～v6 都在 id 範圍內），候選 v7、v8 取第一筆 v7；不是 v6、也不是最大 id v8
        assert got == [ids[2], ids[6]]
    finally:
        command.upgrade(cfg, "head")
        truncate_business_tables(migrated_engine)


def test_0018_course_往返(migrated_engine, test_database_url):
    """Story 8.1：降到 0017 兩張課程表消失，升回 0018 兩條 EXCLUDE 與外鍵都在。"""
    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0017")
        assert not {"course", "course_session"} & set(inspect(migrated_engine).get_table_names())
        command.upgrade(cfg, "0018")
        assert {"course", "course_session"} <= set(inspect(migrated_engine).get_table_names())
        with migrated_engine.connect() as c:
            names = {r[0] for r in c.execute(text("SELECT conname FROM pg_constraint WHERE contype = 'x'"))}
        assert {"ex_course_session_classroom", "ex_course_session_coach"} <= names
    finally:
        command.upgrade(cfg, "head")


def test_0019_enrollment_往返(migrated_engine, test_database_url):
    """Story 8.3：降到 0018 報名表消失，升回 0019 partial unique 與索引都在。"""
    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "0018")
        assert "enrollment" not in set(inspect(migrated_engine).get_table_names())
        command.upgrade(cfg, "0019")
        assert "enrollment" in set(inspect(migrated_engine).get_table_names())
        with migrated_engine.connect() as c:
            names = {r[0] for r in c.execute(text("SELECT indexname FROM pg_indexes WHERE tablename = 'enrollment'"))}
        assert {"uq_enrollment_active", "ix_enrollment_session_status"} <= names
    finally:
        command.upgrade(cfg, "head")


def _enrollment_index_statuses(engine) -> set[str]:
    """uq_enrollment_active 的 WHERE 條件裡列出的狀態（查 pg_indexes.indexdef）。"""
    import re

    with engine.connect() as c:
        d = c.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_enrollment_active'")).scalar_one()
    return set(re.findall(r"'(\w+)'::character varying", d))


_THREE = {"enrolled", "waitlisted", "pending_payment"}
_FIVE = _THREE | {"attended", "absent"}


def test_0020_enrollment唯一索引納入已點名狀態_往返(migrated_engine, test_database_url):
    """Story 8.8 修正：降到 0019 條件為三個狀態，升回 0020 為五個狀態；索引名稱不變。"""
    cfg = alembic_config(test_database_url)
    try:
        assert _enrollment_index_statuses(migrated_engine) == _FIVE
        command.downgrade(cfg, "0019")
        assert _enrollment_index_statuses(migrated_engine) == _THREE
        command.upgrade(cfg, "0020")
        assert _enrollment_index_statuses(migrated_engine) == _FIVE
    finally:
        command.upgrade(cfg, "head")


def test_0020_已有重複報名時中止_不刪資料_索引維持舊版(env, migrated_engine, test_database_url):
    from tests.conftest import truncate_business_tables
    from tests.integration.test_enrollment import add_member, rows, seed_enrollment, setup

    cfg = alembic_config(test_database_url)
    try:
        _, engine, _, _, sid, _ = setup(env)
        m = add_member(engine, "dup@x.com")
        first = seed_enrollment(engine, m, sid, "attended")
        command.downgrade(cfg, "0019")  # 舊索引不含 attended，才造得出重複（0019 的漏洞）
        second = seed_enrollment(engine, m, sid, "attended")
        with pytest.raises(RuntimeError, match="重複報名") as exc:
            command.upgrade(cfg, "0020")
        assert f"member_id={m} session_id={sid}" in str(exc.value) and str([first, second]) in str(exc.value)
        assert [r["id"] for r in rows(engine, "SELECT id FROM enrollment ORDER BY id")] == [first, second]
        assert {r["status"] for r in rows(engine, "SELECT status FROM enrollment")} == {"attended"}
        assert _enrollment_index_statuses(engine) == _THREE
        with engine.connect() as c:
            assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0019"
    finally:
        truncate_business_tables(migrated_engine)
        command.upgrade(cfg, "head")
