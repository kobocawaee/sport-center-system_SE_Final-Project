"""notification 的資料存取（AD-1：此表只由 identity 寫入）。不開交易、不 commit。"""
from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_notification(session: Session, *, member_id: int, event_type: str, content: str, created_at) -> None:
    session.execute(
        text(
            "INSERT INTO notification (member_id, event_type, content, created_at) "
            "VALUES (:member_id, :event_type, :content, :created_at)"
        ),
        {"member_id": member_id, "event_type": event_type, "content": content, "created_at": created_at},
    )


def count_for_member(session: Session, member_id: int) -> int:
    return session.execute(
        text("SELECT count(*) FROM notification WHERE member_id = :m"), {"m": member_id}
    ).scalar_one()


def list_for_member(session: Session, member_id: int, limit: int) -> list[dict]:
    """本人的通知，新到舊；同時間以 id 由大到小。"""
    rows = session.execute(
        text(
            "SELECT id, event_type, content, created_at FROM notification "
            "WHERE member_id = :m ORDER BY created_at DESC, id DESC LIMIT :limit"
        ),
        {"m": member_id, "limit": limit},
    ).mappings().all()
    return [dict(r) for r in rows]
