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
    """目前點數：未撤銷、且 created_at「大於」最近一次未取消停權的 created_at 的違規筆數（沒停權過則全部）。

    刻意用時間點而非 start_date：觸發停權的違規與停權同交易、同一個 now，「大於」剛好排除它。"""
    return session.execute(
        text(
            "SELECT count(*) FROM violation WHERE member_id = :m AND revoked = false AND created_at > "
            "COALESCE((SELECT max(created_at) FROM suspension WHERE member_id = :m AND cancelled = false), "
            "'-infinity'::timestamptz)"
        ),
        {"m": member_id},
    ).scalar_one()


def find_active_suspension(session: Session, member_id: int, today: date) -> dict | None:
    """today 落在 [start_date, end_date] 且未取消的停權；有多筆時取結束日最晚者。"""
    row = session.execute(
        text(
            "SELECT id, start_date, end_date FROM suspension WHERE member_id = :m AND cancelled = false "
            "AND start_date <= :t AND end_date >= :t ORDER BY end_date DESC, id DESC LIMIT 1"
        ),
        {"m": member_id, "t": today},
    ).mappings().first()
    return dict(row) if row else None


def insert_suspension(session: Session, member_id: int, start_date: date, end_date: date, created_at: datetime) -> int:
    return session.execute(
        text(
            "INSERT INTO suspension (member_id, start_date, end_date, created_at) "
            "VALUES (:m, :s, :e, :at) RETURNING id"
        ),
        {"m": member_id, "s": start_date, "e": end_date, "at": created_at},
    ).scalar_one()
