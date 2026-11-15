"""票種的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

_SELECT = (
    "SELECT t.id, t.name, t.venue_id, v.name AS venue_name, t.kind, t.uses, t.valid_days, t.price, t.status, t.created_at "
    "FROM ticket_type t JOIN venue v ON v.id = t.venue_id"
)
_UPDATABLE = {"name", "venue_id", "kind", "uses", "valid_days", "price", "status"}


def list_ticket_types(session: Session, *, status: str | None) -> list[dict]:
    clause, params = "", {}
    if status is not None:
        clause, params = " WHERE t.status = :status", {"status": status}
    rows = session.execute(text(f"{_SELECT}{clause} ORDER BY t.id"), params).mappings().all()
    return [dict(r) for r in rows]


def get_ticket_type(session: Session, ticket_type_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE OF t" if for_update else ""
    row = session.execute(text(f"{_SELECT} WHERE t.id = :id{lock}"), {"id": ticket_type_id}).mappings().first()
    return dict(row) if row else None


def insert_ticket_type(session: Session, data: dict, created_at: datetime) -> int:
    return session.execute(
        text(
            "INSERT INTO ticket_type (name, venue_id, kind, uses, valid_days, price, status, created_at) "
            "VALUES (:name, :venue_id, :kind, :uses, :valid_days, :price, 'active', :created_at) RETURNING id"
        ),
        {**data, "created_at": created_at},
    ).scalar_one()


def update_ticket_type(session: Session, ticket_type_id: int, changes: dict) -> None:
    allowed = {k: v for k, v in changes.items() if k in _UPDATABLE}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    session.execute(text(f"UPDATE ticket_type SET {sets} WHERE id = :id"), {**allowed, "id": ticket_type_id})
