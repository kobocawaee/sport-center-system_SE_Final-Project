"""payment 的資料存取（此表的 INSERT 只在 payments 模組；不開交易、不 commit）。"""
from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_payment(
    session: Session,
    *,
    member_id: int,
    source_type: str,
    source_id: int,
    amount: int,
    type_: str,
    method: str,
    staff_id: int | None,
    idempotency_key: str | None,
    created_at,
    request_hash: str | None = None,
) -> int:
    return session.execute(
        text(
            "INSERT INTO payment (member_id, source_type, source_id, amount, type, method, staff_id, "
            "idempotency_key, request_hash, created_at) VALUES (:member_id, :source_type, :source_id, :amount, :type, "
            ":method, :staff_id, :key, :request_hash, :created_at) RETURNING id"
        ),
        {
            "member_id": member_id,
            "source_type": source_type,
            "source_id": source_id,
            "amount": amount,
            "type": type_,
            "method": method,
            "staff_id": staff_id,
            "key": idempotency_key,
            "request_hash": request_hash,
            "created_at": created_at,
        },
    ).scalar_one()


def find_by_key(session: Session, member_id: int, idempotency_key: str):
    """以 (member_id, idempotency_key) 查既有付款列；沒有回 None。"""
    return (
        session.execute(
            text(
                "SELECT id, source_type, source_id, amount, request_hash FROM payment "
                "WHERE member_id = :m AND idempotency_key = :k"
            ),
            {"m": member_id, "k": idempotency_key},
        )
        .mappings()
        .first()
    )
