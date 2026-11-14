"""價格規則的資料存取。不開交易、不 commit。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_COLUMNS = "id, venue_id, time_type, price, effective_date, created_at"


def list_price_rules(session: Session, venue_id: int | None, time_type: str | None = None) -> list[dict]:
    where, params = [], {}
    if venue_id is not None:
        where.append("venue_id = :v")
        params["v"] = venue_id
    if time_type is not None:
        where.append("time_type = :t")
        params["t"] = time_type
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    rows = session.execute(
        text(f"SELECT {_COLUMNS} FROM price_rule{clause} ORDER BY venue_id, time_type, effective_date DESC"), params
    ).mappings().all()
    return [dict(r) for r in rows]


def insert_price_rule(session: Session, data: dict, created_at: datetime) -> dict | None:
    """新增；同 (場地, 時段類型, 生效日) 已存在（含並行）回 None。"""
    try:
        with session.begin_nested():  # savepoint：衝突時外層交易仍可用
            row = session.execute(
                text(
                    "INSERT INTO price_rule (venue_id, time_type, price, effective_date, created_at) "
                    f"VALUES (:venue_id, :time_type, :price, :effective_date, :created_at) RETURNING {_COLUMNS}"
                ),
                {**data, "created_at": created_at},
            ).mappings().one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_price_rule_venue_type_date":
            return None
        raise
    return dict(row)


_OCCUPYING = ("pending_payment", "confirmed", "in_use", "completed")


def list_occupying_reservations(
    session: Session, venue_id: int, day_start: datetime, day_end: datetime, now: datetime
) -> list[dict]:
    """與 [day_start, day_end) 重疊、仍占時段的預約；已逾期（deadline ≤ now）的待繳費不算（惰性逾期，AD-5）。"""
    rows = session.execute(
        text(
            "SELECT id, start_at, end_at, status FROM reservation "
            "WHERE venue_id = :v AND start_at < :e AND end_at > :s AND status = ANY(:st) "
            "AND (status <> 'pending_payment' OR payment_deadline > :now) ORDER BY start_at"
        ),
        {"v": venue_id, "s": day_start, "e": day_end, "st": list(_OCCUPYING), "now": now},
    ).mappings().all()
    return [dict(r) for r in rows]


def sum_booked_hours(session: Session, member_id: int, venue_ids: list[int], use_date, now: datetime) -> int:
    """會員在使用日、這些場地的占時段預約總小時（預約皆為整點，故取整）。"""
    hours = session.execute(
        text(
            "SELECT COALESCE(SUM(EXTRACT(EPOCH FROM (end_at - start_at)) / 3600), 0) FROM reservation "
            "WHERE member_id = :m AND venue_id = ANY(:v) AND use_date = :d AND status = ANY(:st) "
            "AND (status <> 'pending_payment' OR payment_deadline > :now)"
        ),
        {"m": member_id, "v": venue_ids, "d": use_date, "st": list(_OCCUPYING), "now": now},
    ).scalar_one()
    return int(hours)
