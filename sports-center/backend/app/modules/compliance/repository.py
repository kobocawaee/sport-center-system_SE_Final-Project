"""違規紀錄的資料存取。不開交易、不 commit。"""
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def insert_violation(
    session: Session, member_id: int, source_type: str, source_id: int, reason: str, created_at: datetime
) -> int | None:
    """新增違規；同來源已有未撤銷違規（含並行）回 None，外層交易仍可用（savepoint）。"""
    try:
        with session.begin_nested():
            return session.execute(
                text(
                    "INSERT INTO violation (member_id, source_type, source_id, reason, created_at) "
                    "VALUES (:m, :st, :sid, :r, :at) RETURNING id"
                ),
                {"m": member_id, "st": source_type, "sid": source_id, "r": reason, "at": created_at},
            ).scalar_one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_violation_source_active":
            return None
        raise


def count_points(session: Session, member_id: int) -> int:
    """目前點數：未撤銷、且 id「大於」最近一次未取消停權的 trigger_violation_id 的違規筆數（沒停權過則全部）。

    刻意用違規 id 而非 created_at（Story 7.3）：同一次排程的多筆違規 created_at 相同，id 才分得出先後；
    觸發停權的那一筆 id 等於 trigger_violation_id，「大於」剛好排除它。"""
    return session.execute(
        text(
            "SELECT count(*) FROM violation WHERE member_id = :m AND revoked = false AND id > "
            "COALESCE((SELECT max(trigger_violation_id) FROM suspension WHERE member_id = :m AND cancelled = false), 0)"
        ),
        {"m": member_id},
    ).scalar_one()


def find_active_suspension(session: Session, member_id: int, today: date) -> dict | None:
    """today 落在 [start_date, end_date] 且未取消的停權；有多筆時取 trigger_violation_id 最大者（與 count_points 同一排序）。"""
    row = session.execute(
        text(
            "SELECT id, start_date, end_date, trigger_violation_id FROM suspension WHERE member_id = :m AND cancelled = false "
            "AND start_date <= :t AND end_date >= :t ORDER BY trigger_violation_id DESC, id DESC LIMIT 1"
        ),
        {"m": member_id, "t": today},
    ).mappings().first()
    return dict(row) if row else None


def insert_suspension(
    session: Session, member_id: int, start_date: date, end_date: date, created_at: datetime, trigger_violation_id: int
) -> int:
    return session.execute(
        text(
            "INSERT INTO suspension (member_id, start_date, end_date, created_at, trigger_violation_id) "
            "VALUES (:m, :s, :e, :at, :v) RETURNING id"
        ),
        {"m": member_id, "s": start_date, "e": end_date, "at": created_at, "v": trigger_violation_id},
    ).scalar_one()


def get_violation(session: Session, violation_id: int, for_update: bool = False) -> dict | None:
    row = session.execute(
        text("SELECT * FROM violation WHERE id = :v" + (" FOR UPDATE" if for_update else "")), {"v": violation_id}
    ).mappings().first()
    return dict(row) if row else None


def find_unrevoked_by_source(session: Session, source_type: str, source_id: int) -> dict | None:
    row = session.execute(
        text("SELECT * FROM violation WHERE source_type = :st AND source_id = :sid AND revoked = false"),
        {"st": source_type, "sid": source_id},
    ).mappings().first()
    return dict(row) if row else None


def mark_revoked(session: Session, violation_id: int, staff_id: int, reason: str, at: datetime) -> None:
    session.execute(
        text(
            "UPDATE violation SET revoked = true, revoke_reason = :r, revoked_by = :s, revoked_at = :at WHERE id = :v"
        ),
        {"v": violation_id, "s": staff_id, "r": reason, "at": at},
    )


def lock_latest_suspension(session: Session, member_id: int) -> dict | None:
    """最近一次未取消停權（以 trigger_violation_id 排序，與 count_points 一致），加鎖，並附上「上一次未取消停權」的觸發 id。"""
    row = session.execute(
        text(
            "SELECT id, start_date, end_date, trigger_violation_id FROM suspension "
            "WHERE member_id = :m AND cancelled = false ORDER BY trigger_violation_id DESC, id DESC LIMIT 1 FOR UPDATE"
        ),
        {"m": member_id},
    ).mappings().first()
    if row is None:
        return None
    s = dict(row)
    s["previous_trigger_id"] = session.execute(
        text(
            "SELECT COALESCE(max(trigger_violation_id), 0) FROM suspension "
            "WHERE member_id = :m AND cancelled = false AND trigger_violation_id < :t"
        ),
        {"m": member_id, "t": s["trigger_violation_id"]},
    ).scalar_one()
    return s


def cancel_suspension(session: Session, suspension_id: int) -> None:
    session.execute(text("UPDATE suspension SET cancelled = true WHERE id = :s"), {"s": suspension_id})




_VIEW_SQL = (
    "SELECT v.id, v.source_type, v.source_id, v.reason, v.created_at AS occurred_at, v.revoked, "
    "v.revoke_reason, v.revoked_at, st.name AS revoked_by_name "
    "FROM violation v LEFT JOIN staff st ON st.id = v.revoked_by "
)


def get_violation_view(session: Session, violation_id: int) -> dict:
    return dict(session.execute(text(_VIEW_SQL + "WHERE v.id = :v"), {"v": violation_id}).mappings().one())


def list_violations(session: Session, member_id: int) -> list[dict]:
    """會員全部違規（含已撤銷），新到舊；附撤銷員工姓名。"""
    rows = session.execute(
        text(_VIEW_SQL + "WHERE v.member_id = :m ORDER BY v.created_at DESC, v.id DESC"), {"m": member_id}
    ).mappings().all()
    return [dict(r) for r in rows]
