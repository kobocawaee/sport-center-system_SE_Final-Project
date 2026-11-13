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
) -> int:
    return session.execute(
        text(
            "INSERT INTO payment (member_id, source_type, source_id, amount, type, method, staff_id, "
            "idempotency_key, created_at) VALUES (:member_id, :source_type, :source_id, :amount, :type, "
            ":method, :staff_id, :key, :created_at) RETURNING id"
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
            "created_at": created_at,
        },
    ).scalar_one()
