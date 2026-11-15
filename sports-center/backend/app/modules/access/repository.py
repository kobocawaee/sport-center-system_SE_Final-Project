"""票種的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import date, datetime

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


def insert_member_ticket(
    session: Session,
    *,
    member_id: int,
    ticket_type_id: int,
    venue_id: int,
    kind: str,
    total_uses: int | None,
    remaining_uses: int | None,
    start_date: date,
    end_date: date,
    amount_payable: int,
    created_at: datetime,
) -> int:
    """建立會員票券（status=active）。欄位由呼叫端從鎖住的票種列複製，資料庫 CHECK 為最後防線。"""
    return session.execute(
        text(
            "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, "
            "start_date, end_date, status, amount_payable, created_at) "
            "VALUES (:member_id, :ticket_type_id, :venue_id, :kind, :total_uses, :remaining_uses, "
            ":start_date, :end_date, 'active', :amount_payable, :created_at) RETURNING id"
        ),
        {
            "member_id": member_id, "ticket_type_id": ticket_type_id, "venue_id": venue_id, "kind": kind,
            "total_uses": total_uses, "remaining_uses": remaining_uses, "start_date": start_date,
            "end_date": end_date, "amount_payable": amount_payable, "created_at": created_at,
        },
    ).scalar_one()
