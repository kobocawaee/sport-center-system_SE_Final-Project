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


def refund_totals(session: Session, source_type: str, source_id: int) -> dict:
    """該來源的付款合計、退款合計，以及原付款列的 member_id／method（無付款列時 paid_count 為 0）。"""
    row = session.execute(
        text(
            "SELECT coalesce(sum(amount) FILTER (WHERE type = 'payment'), 0) AS paid, "
            "coalesce(sum(amount) FILTER (WHERE type = 'refund'), 0) AS refunded, "
            "count(*) FILTER (WHERE type = 'payment') AS paid_count, "
            "max(member_id) FILTER (WHERE type = 'payment') AS member_id, "
            "max(method) FILTER (WHERE type = 'payment') AS method "
            "FROM payment WHERE source_type = :st AND source_id = :sid"
        ),
        {"st": source_type, "sid": source_id},
    ).mappings().one()
    return dict(row)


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


def member_no_of(session: Session, member_id: int) -> str | None:
    return session.execute(text("SELECT member_no FROM member WHERE id = :m"), {"m": member_id}).scalar()


def list_payments(
    session: Session,
    *,
    member_id: int | None,
    member_no: str | None,
    source_type: str | None,
    start,
    end,
    limit: int,
    offset: int,
) -> tuple[list[dict], int]:
    """查詢付款列（唯讀）。`start`（含）、`end`（不含）為 aware datetime；任一條件為 None 即不篩。"""
    where = [
        "(CAST(:member_id AS bigint) IS NULL OR p.member_id = :member_id)",
        "(CAST(:member_no AS text) IS NULL OR m.member_no = :member_no)",
        "(CAST(:source_type AS text) IS NULL OR p.source_type = :source_type)",
        "(CAST(:start AS timestamptz) IS NULL OR p.created_at >= :start)",
        "(CAST(:end AS timestamptz) IS NULL OR p.created_at < :end)",
    ]
    params = {
        "member_id": member_id, "member_no": member_no, "source_type": source_type,
        "start": start, "end": end, "limit": limit, "offset": offset,
    }
    frm = "FROM payment p JOIN member m ON m.id = p.member_id LEFT JOIN staff s ON s.id = p.staff_id WHERE " + " AND ".join(where)
    total = session.execute(text("SELECT count(*) " + frm), params).scalar_one()
    rows = (
        session.execute(
            text(
                "SELECT p.id, p.created_at, m.member_no, m.name AS member_name, p.source_type, p.source_id, "
                "p.type, p.method, p.amount, s.name AS staff_name " + frm +
                " ORDER BY p.created_at DESC, p.id DESC LIMIT :limit OFFSET :offset"
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows], total
