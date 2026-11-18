"""課程的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_SELECT = (
    "SELECT c.id, c.name, c.coach_id, s.name AS coach_name, c.classroom_id, v.name AS classroom_name, "
    "c.seat_limit, c.price, c.description, c.status, c.created_at "
    "FROM course c JOIN staff s ON s.id = c.coach_id JOIN venue v ON v.id = c.classroom_id"
)
_UPDATABLE = {"name", "coach_id", "classroom_id", "seat_limit", "price", "description", "status"}


def list_courses(session: Session) -> list[dict]:
    rows = session.execute(text(f"{_SELECT} ORDER BY c.id")).mappings().all()
    return [dict(r) for r in rows]


def get_course(session: Session, course_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE OF c" if for_update else ""
    row = session.execute(text(f"{_SELECT} WHERE c.id = :id{lock}"), {"id": course_id}).mappings().first()
    return dict(row) if row else None


def insert_course(session: Session, data: dict, created_at: datetime) -> int:
    return session.execute(
        text(
            "INSERT INTO course (name, coach_id, classroom_id, seat_limit, price, description, status, created_at) "
            "VALUES (:name, :coach_id, :classroom_id, :seat_limit, :price, :description, 'active', :created_at) "
            "RETURNING id"
        ),
        {"description": None, **data, "created_at": created_at},
    ).scalar_one()


def update_course(session: Session, course_id: int, changes: dict) -> None:
    allowed = {k: v for k, v in changes.items() if k in _UPDATABLE}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    session.execute(text(f"UPDATE course SET {sets} WHERE id = :id"), {**allowed, "id": course_id})


def sync_future_sessions(session: Session, course_id: int, coach_id: int, classroom_id: int, now: datetime) -> bool:
    """把該課程「尚未開始且 open」的場次改為新的教練與教室。

    違反 EXCLUDE（同教練或同教室時段重疊）回 False（savepoint 已回滾，場次未動）；成功回 True。
    """
    try:
        with session.begin_nested():
            session.execute(
                text(
                    "UPDATE course_session SET coach_id = :coach, classroom_id = :room "
                    "WHERE course_id = :cid AND status = 'open' AND start_at > :now"
                ),
                {"coach": coach_id, "room": classroom_id, "cid": course_id, "now": now},
            )
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) in (
            "ex_course_session_coach",
            "ex_course_session_classroom",
        ):
            return False
        raise
    return True


def find_conflicts(session: Session, course_id: int, coach_id: int, classroom_id: int, now: datetime) -> list[dict]:
    """改教練／教室時，與「其他課程」開課場次衝突的場次（含衝突原因 coach／classroom），依開始時間排序。"""
    rows = session.execute(
        text(
            "SELECT o.id, o.course_id, c.name AS course_name, o.start_at, o.end_at, r.reason "
            "FROM course_session m "
            "JOIN course_session o ON o.course_id <> m.course_id AND o.status = 'open' "
            "  AND tstzrange(o.start_at, o.end_at, '[)') && tstzrange(m.start_at, m.end_at, '[)') "
            "JOIN course c ON c.id = o.course_id "
            "CROSS JOIN LATERAL (VALUES ('coach', o.coach_id = :coach), ('classroom', o.classroom_id = :room)) "
            "  AS r(reason, hit) "
            "WHERE m.course_id = :cid AND m.status = 'open' AND m.start_at > :now AND r.hit "
            "ORDER BY o.start_at, o.id, r.reason"
        ),
        {"cid": course_id, "coach": coach_id, "room": classroom_id, "now": now},
    ).mappings().all()
    return [dict(r) for r in rows]
