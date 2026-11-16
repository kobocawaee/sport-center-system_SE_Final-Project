"""違規紀錄的資料存取。不開交易、不 commit。"""
from datetime import datetime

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


def count_active_violations(session: Session, member_id: int) -> int:
    """該會員未撤銷的違規筆數。"""
    return session.execute(
        text("SELECT count(*) FROM violation WHERE member_id = :m AND revoked = false"), {"m": member_id}
    ).scalar_one()
