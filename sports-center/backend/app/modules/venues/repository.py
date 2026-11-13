"""場地的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

_COLUMNS = "id, name, venue_type, usage_mode, capacity, open_time, close_time, status, created_at"
_UPDATABLE = {"name", "venue_type", "usage_mode", "capacity", "open_time", "close_time", "status"}


def list_venues(
    session: Session, *, include_inactive: bool, usage_mode: str | None, venue_type: str | None
) -> list[dict]:
    where, params = [], {}
    if not include_inactive:
        where.append("status = 'open'")
    if usage_mode is not None:
        where.append("usage_mode = :usage_mode")
        params["usage_mode"] = usage_mode
    if venue_type is not None:
        where.append("venue_type = :venue_type")
        params["venue_type"] = venue_type
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    rows = session.execute(text(f"SELECT {_COLUMNS} FROM venue{clause} ORDER BY id"), params).mappings().all()
    return [dict(r) for r in rows]


def insert_venue(session: Session, data: dict, created_at: datetime) -> dict:
    row = session.execute(
        text(
            "INSERT INTO venue (name, venue_type, usage_mode, capacity, open_time, close_time, status, created_at) "
            "VALUES (:name, :venue_type, :usage_mode, :capacity, :open_time, :close_time, :status, :created_at) "
            f"RETURNING {_COLUMNS}"
        ),
        {**data, "created_at": created_at},
    ).mappings().one()
    return dict(row)


def get_venue(session: Session, venue_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE" if for_update else ""
    row = session.execute(text(f"SELECT {_COLUMNS} FROM venue WHERE id = :id{lock}"), {"id": venue_id}).mappings().first()
    return dict(row) if row else None


def update_venue(session: Session, venue_id: int, changes: dict) -> dict | None:
    allowed = {k: v for k, v in changes.items() if k in _UPDATABLE}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    row = session.execute(
        text(f"UPDATE venue SET {sets} WHERE id = :id RETURNING {_COLUMNS}"), {**allowed, "id": venue_id}
    ).mappings().first()
    return dict(row) if row else None
