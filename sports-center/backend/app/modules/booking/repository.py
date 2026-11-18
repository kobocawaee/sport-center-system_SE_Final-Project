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


_RES_COLUMNS = "id, member_id, venue_id, use_date, start_at, end_at, status, amount_payable, payment_deadline, created_at"


def cancel_expired_overlapping(session: Session, venue_id: int, start_at: datetime, end_at: datetime, now: datetime) -> int:
    """把與 [start_at, end_at) 重疊且已逾期的待繳費預約改為 cancelled／payment_timeout（惰性逾期，AD-5）。"""
    return session.execute(
        text(
            "UPDATE reservation SET status = 'cancelled', cancel_reason = 'payment_timeout' "
            "WHERE venue_id = :v AND status = 'pending_payment' AND payment_deadline <= :now "
            "AND start_at < :e AND end_at > :s"
        ),
        {"v": venue_id, "s": start_at, "e": end_at, "now": now},
    ).rowcount


def insert_reservation(session: Session, data: dict) -> dict | None:
    """新增待繳費預約；違反 EXCLUDE（時段重疊，含並行）回 None。"""
    try:
        with session.begin_nested():  # savepoint：衝突時外層交易仍可用
            row = session.execute(
                text(
                    "INSERT INTO reservation (member_id, venue_id, use_date, start_at, end_at, status, "
                    "amount_payable, payment_deadline, created_at) VALUES (:member_id, :venue_id, :use_date, "
                    ":start_at, :end_at, 'pending_payment', :amount_payable, :payment_deadline, :created_at) "
                    f"RETURNING {_RES_COLUMNS}"
                ),
                data,
            ).mappings().one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "ex_reservation_no_overlap":
            return None
        raise
    return dict(row)


def list_affected_reservations(session: Session, venue_id: int, now: datetime, *, for_update: bool = False) -> list[dict]:
    """場地停用／維修會被取消的預約（Story 6.4）：已確認且未開始，或未逾期的待繳費；帶會員、使用日與應付金額。
    `for_update` 以 `FOR UPDATE OF r` 只鎖預約列；依 member_id、開始時間、id 排序，輸出順序固定。"""
    lock = " FOR UPDATE OF r" if for_update else ""
    rows = session.execute(
        text(
            "SELECT r.id, r.member_id, r.use_date, r.start_at, r.end_at, r.status, r.amount_payable "
            "FROM reservation r WHERE r.venue_id = :v AND r.start_at > :now "
            "AND (r.status = 'confirmed' OR (r.status = 'pending_payment' AND r.payment_deadline > :now)) "
            f"ORDER BY r.member_id, r.start_at, r.id{lock}"
        ),
        {"v": venue_id, "now": now},
    ).mappings().all()
    return [dict(r) for r in rows]


def get_reservation(session: Session, reservation_id: int, *, for_update: bool = False) -> dict | None:
    """依 id 取預約（含場地名）；`for_update` 只鎖 reservation 列（`OF r`），不連帶鎖場地。"""
    lock = " FOR UPDATE OF r" if for_update else ""
    row = session.execute(
        text(
            "SELECT r.id, r.member_id, r.venue_id, r.use_date, r.status, r.start_at, r.end_at, r.amount_payable, "
            f"r.payment_deadline, v.name AS venue_name FROM reservation r JOIN venue v ON v.id = r.venue_id "
            f"WHERE r.id = :id{lock}"
        ),
        {"id": reservation_id},
    ).mappings().first()
    return dict(row) if row else None


def confirm_reservation(session: Session, reservation_id: int, now: datetime) -> bool:
    """待繳費且未逾期才改為已確認；回傳是否更新到。"""
    return (
        session.execute(
            text(
                "UPDATE reservation SET status = 'confirmed' "
                "WHERE id = :id AND status = 'pending_payment' AND payment_deadline > :now"
            ),
            {"id": reservation_id, "now": now},
        ).rowcount
        == 1
    )


def list_expired_pending_ids(session: Session, now: datetime) -> list[int]:
    """已到期（deadline <= now）的待繳費預約 id；不持鎖，供 job 的 find_due 使用。"""
    rows = session.execute(
        text(
            "SELECT id FROM reservation WHERE status = 'pending_payment' AND payment_deadline <= :now "
            "ORDER BY payment_deadline, id"
        ),
        {"now": now},
    ).all()
    return [r[0] for r in rows]


def lock_expired_pending(session: Session, reservation_id: int, now: datetime) -> dict | None:
    """FOR UPDATE SKIP LOCKED 並在鎖內重查仍為到期的待繳費；查不到（已處理或被鎖）回 None。"""
    row = session.execute(
        text(
            "SELECT id, member_id, venue_id FROM reservation WHERE id = :id AND status = 'pending_payment' "
            "AND payment_deadline <= :now FOR UPDATE SKIP LOCKED"
        ),
        {"id": reservation_id, "now": now},
    ).mappings().first()
    return dict(row) if row else None


def cancel_for_timeout(session: Session, reservation_id: int) -> None:
    session.execute(
        text("UPDATE reservation SET status = 'cancelled', cancel_reason = 'payment_timeout' WHERE id = :id"),
        {"id": reservation_id},
    )


def list_confirmed_on(session: Session, member_id: int, use_date) -> list[dict]:
    """會員在使用日的已確認預約（含場地名），依開始時間。"""
    rows = session.execute(
        text(
            "SELECT r.id, r.use_date, r.start_at, r.end_at, v.id AS venue_id, v.name AS venue_name "
            "FROM reservation r JOIN venue v ON v.id = r.venue_id "
            "WHERE r.member_id = :m AND r.use_date = :d AND r.status = 'confirmed' ORDER BY r.start_at, r.id"
        ),
        {"m": member_id, "d": use_date},
    ).mappings().all()
    return [dict(r) for r in rows]


def mark_in_use(session: Session, reservation_id: int) -> bool:
    """已確認才改為使用中；回傳是否更新到。"""
    return (
        session.execute(
            text("UPDATE reservation SET status = 'in_use' WHERE id = :id AND status = 'confirmed'"),
            {"id": reservation_id},
        ).rowcount
        == 1
    )


def list_finished_in_use_ids(session: Session, now: datetime) -> list[int]:
    """已到結束時間（end_at <= now）的使用中預約 id；不持鎖。"""
    rows = session.execute(
        text("SELECT id FROM reservation WHERE status = 'in_use' AND end_at <= :now ORDER BY end_at, id"),
        {"now": now},
    ).all()
    return [r[0] for r in rows]


def complete_if_finished(session: Session, reservation_id: int, now: datetime) -> bool:
    """FOR UPDATE SKIP LOCKED 鎖內重查，仍為到期的使用中才改為已完成；回傳是否處理。"""
    row = session.execute(
        text(
            "SELECT id FROM reservation WHERE id = :id AND status = 'in_use' AND end_at <= :now "
            "FOR UPDATE SKIP LOCKED"
        ),
        {"id": reservation_id, "now": now},
    ).first()
    if row is None:
        return False
    session.execute(text("UPDATE reservation SET status = 'completed' WHERE id = :id"), {"id": reservation_id})
    return True


def list_member_reservations(session: Session, member_id: int, status: str | None) -> list[dict]:
    """會員本人的預約（含場地名），依使用日、開始時間由新到舊。"""
    where = " AND r.status = :st" if status else ""
    rows = session.execute(
        text(
            "SELECT r.id, r.status, r.venue_id, v.name AS venue_name, r.use_date, r.start_at, r.end_at, "
            "r.amount_payable, r.cancel_reason, r.payment_deadline FROM reservation r "
            f"JOIN venue v ON v.id = r.venue_id WHERE r.member_id = :m{where} "
            "ORDER BY r.use_date DESC, r.start_at DESC, r.id DESC"
        ),
        {"m": member_id, "st": status},
    ).mappings().all()
    return [dict(r) for r in rows]


def cancel_by_request(session: Session, reservation_id: int, reason: str) -> bool:
    """取消預約（Story 6.2）：只在狀態仍為待繳費／已確認時才更新；回傳是否更新到（已鎖列，正常必為 True）。"""
    return (
        session.execute(
            text(
                "UPDATE reservation SET status = 'cancelled', cancel_reason = :reason "
                "WHERE id = :id AND status IN ('pending_payment', 'confirmed')"
            ),
            {"id": reservation_id, "reason": reason},
        ).rowcount
        == 1
    )


def list_counter_reservations(session: Session, member_id: int, now: datetime) -> list[dict]:
    """櫃台代取消用：會員未來與進行中的預約（待繳費未逾期、已確認、使用中，且尚未結束），依開始時間。"""
    rows = session.execute(
        text(
            "SELECT r.id, r.status, r.venue_id, v.name AS venue_name, r.use_date, r.start_at, r.end_at, r.amount_payable, r.payment_deadline "
            "FROM reservation r JOIN venue v ON v.id = r.venue_id "
            "WHERE r.member_id = :m AND r.end_at > :now "
            "AND (r.status IN ('confirmed', 'in_use') OR (r.status = 'pending_payment' AND r.payment_deadline > :now)) "
            "ORDER BY r.start_at, r.id"
        ),
        {"m": member_id, "now": now},
    ).mappings().all()
    return [dict(r) for r in rows]


def list_confirmed_started(session: Session, now: datetime) -> list[dict]:
    """已確認且已開始（start_at < now）的預約 id 與開始時間；不持鎖，粗篩用，精確判斷由 `is_checkin_expired`。"""
    rows = session.execute(
        text("SELECT id, start_at FROM reservation WHERE status = 'confirmed' AND start_at < :now ORDER BY start_at, id"),
        {"now": now},
    ).mappings().all()
    return [dict(r) for r in rows]


def lock_confirmed(session: Session, reservation_id: int) -> dict | None:
    """FOR UPDATE SKIP LOCKED 並在鎖內重查仍為已確認；查不到（已處理或被鎖）回 None。時間判斷由呼叫端用 `is_checkin_expired`。"""
    row = session.execute(
        text(
            "SELECT id, member_id, venue_id, start_at FROM reservation "
            "WHERE id = :id AND status = 'confirmed' FOR UPDATE SKIP LOCKED"
        ),
        {"id": reservation_id},
    ).mappings().first()
    return dict(row) if row else None


def mark_no_show(session: Session, reservation_id: int) -> bool:
    """已確認才改為未到場；回傳是否更新到。"""
    return (
        session.execute(
            text("UPDATE reservation SET status = 'no_show' WHERE id = :id AND status = 'confirmed'"),
            {"id": reservation_id},
        ).rowcount
        == 1
    )
