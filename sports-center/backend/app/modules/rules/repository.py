"""rule_parameter 的寫入與 rule_parameter_log（只 INSERT）。不得 commit。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session


def list_all(session: Session) -> list[dict]:
    rows = session.execute(
        text("SELECT param_key, param_value, value_type, description, updated_at FROM rule_parameter ORDER BY param_key")
    ).mappings()
    return [dict(r) for r in rows]


def lock_one(session: Session, key: str) -> dict | None:
    """鎖該參數列再讀舊值：兩個同時修改會依序進行，log 的 old_value 才正確。"""
    row = session.execute(
        text(
            "SELECT param_key, param_value, value_type, description, updated_at FROM rule_parameter "
            "WHERE param_key = :k FOR UPDATE"
        ),
        {"k": key},
    ).mappings().one_or_none()
    return dict(row) if row else None


def update_value(session: Session, key: str, value: str, now: datetime) -> None:
    session.execute(
        text("UPDATE rule_parameter SET param_value = :v, updated_at = :now WHERE param_key = :k"),
        {"v": value, "now": now, "k": key},
    )


def insert_log(session: Session, key: str, old: str, new: str, staff_id: int, now: datetime) -> None:
    session.execute(
        text(
            "INSERT INTO rule_parameter_log (param_key, old_value, new_value, changed_by, changed_at) "
            "VALUES (:k, :o, :n, :by, :now)"
        ),
        {"k": key, "o": old, "n": new, "by": staff_id, "now": now},
    )
