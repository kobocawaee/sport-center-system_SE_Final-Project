"""課程的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_SELECT = (
    "SELECT c.id, c.name, c.coach_id, s.name AS coach_name, c.classroom_id, v.name AS classroom_name, "
    "c.seat_limit, c.price, c.description, c.status, c.created_at "
    "FROM course c JOIN staff s ON s.id = c.coach_id JOIN venue v ON v.id = c.classroom_id"
)
_UPDATABLE = {"name", "coach_id", "classroom_id", "seat_limit", "price", "description", "status"}


def list_courses(session: Session) -> list[dict]:
    rows = session.execute(text(f"{_SELECT} ORDER BY c.id")).mappings().all()
    return [dict(r) for r in rows]


def get_course(session: Session, course_id: int, *, for_update: bool = False) -> dict | None:
    if for_update:
        # 單表上鎖：帶 JOIN 的 FOR UPDATE OF c 在等鎖後，若 coach_id／classroom_id 已被別人改掉，
        # PostgreSQL 以新版本重檢 JOIN 條件會把整列濾掉（假 404、且其實沒鎖到）。先鎖 course 列，再不加鎖讀完整列。
        locked = session.execute(text("SELECT id FROM course WHERE id = :id FOR UPDATE"), {"id": course_id}).first()
        if locked is None:
            return None
    row = session.execute(text(f"{_SELECT} WHERE c.id = :id"), {"id": course_id}).mappings().first()
    return dict(row) if row else None


def insert_course(session: Session, data: dict, created_at: datetime) -> int:
    return session.execute(
        text(
            "INSERT INTO course (name, coach_id, classroom_id, seat_limit, price, description, status, created_at) "
            "VALUES (:name, :coach_id, :classroom_id, :seat_limit, :price, :description, 'active', :created_at) "
            "RETURNING id"
        ),
        {"description": None, **data, "created_at": created_at},
    ).scalar_one()


def update_course(session: Session, course_id: int, changes: dict) -> None:
    allowed = {k: v for k, v in changes.items() if k in _UPDATABLE}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    session.execute(text(f"UPDATE course SET {sets} WHERE id = :id"), {**allowed, "id": course_id})


def sync_future_sessions(session: Session, course_id: int, coach_id: int, classroom_id: int, now: datetime) -> bool:
    """把該課程「尚未開始且 open」的場次改為新的教練與教室。

    違反 EXCLUDE（同教練或同教室時段重疊）回 False（savepoint 已回滾，場次未動）；成功回 True。
    """
    try:
        with session.begin_nested():
            session.execute(
                text(
                    "UPDATE course_session SET coach_id = :coach, classroom_id = :room "
                    "WHERE course_id = :cid AND status = 'open' AND start_at > :now"
                ),
                {"coach": coach_id, "room": classroom_id, "cid": course_id, "now": now},
            )
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) in (
            "ex_course_session_coach",
            "ex_course_session_classroom",
        ):
            return False
        raise
    return True


def find_conflicts(session: Session, course_id: int, coach_id: int, classroom_id: int, now: datetime) -> list[dict]:
    """改教練／教室時，與「其他課程」開課場次衝突的場次（含衝突原因 coach／classroom），依開始時間排序。"""
    rows = session.execute(
        text(
            "SELECT o.id, o.course_id, c.name AS course_name, o.start_at, o.end_at, r.reason "
            "FROM course_session m "
            "JOIN course_session o ON o.course_id <> m.course_id AND o.status = 'open' "
            "  AND tstzrange(o.start_at, o.end_at, '[)') && tstzrange(m.start_at, m.end_at, '[)') "
            "JOIN course c ON c.id = o.course_id "
            "CROSS JOIN LATERAL (VALUES ('coach', o.coach_id = :coach), ('classroom', o.classroom_id = :room)) "
            "  AS r(reason, hit) "
            "WHERE m.course_id = :cid AND m.status = 'open' AND m.start_at > :now AND r.hit "
            "ORDER BY o.start_at, o.id, r.reason"
        ),
        {"cid": course_id, "coach": coach_id, "room": classroom_id, "now": now},
    ).mappings().all()
    return [dict(r) for r in rows]


_EXCLUDES = ("ex_course_session_coach", "ex_course_session_classroom")
_SESSION_SELECT = (
    "SELECT x.id, x.course_id, c.name AS course_name, x.coach_id, k.name AS coach_name, "
    "x.classroom_id, v.name AS classroom_name, x.session_date, x.start_at, x.end_at, x.status "
    "FROM course_session x JOIN course c ON c.id = x.course_id "
    "JOIN staff k ON k.id = x.coach_id JOIN venue v ON v.id = x.classroom_id"
)


def insert_session(
    session: Session, course: dict, session_date: date, start_at: datetime, end_at: datetime, created_at: datetime
) -> int | None:
    """寫入 open 場次；違反教練或教室 EXCLUDE（savepoint 已回滾）回 None。"""
    try:
        with session.begin_nested():
            return session.execute(
                text(
                    "INSERT INTO course_session (course_id, classroom_id, coach_id, session_date, start_at, end_at, "
                    "status, created_at) VALUES (:cid, :room, :coach, :d, :s, :e, 'open', :now) RETURNING id"
                ),
                {"cid": course["id"], "room": course["classroom_id"], "coach": course["coach_id"],
                 "d": session_date, "s": start_at, "e": end_at, "now": created_at},
            ).scalar_one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) in _EXCLUDES:
            return None
        raise


def find_overlaps(session: Session, coach_id: int, classroom_id: int, start_at: datetime, end_at: datetime) -> list[dict]:
    """與時段重疊的 open 場次（含衝突原因 coach／classroom），依開始時間排序。"""
    rows = session.execute(
        text(
            "SELECT o.id, o.course_id, c.name AS course_name, o.start_at, o.end_at, r.reason "
            "FROM course_session o JOIN course c ON c.id = o.course_id "
            "CROSS JOIN LATERAL (VALUES ('coach', o.coach_id = :coach), ('classroom', o.classroom_id = :room)) "
            "  AS r(reason, hit) "
            "WHERE o.status = 'open' AND r.hit AND tstzrange(o.start_at, o.end_at, '[)') && tstzrange(:s, :e, '[)') "
            "ORDER BY o.start_at, o.id, r.reason"
        ),
        {"coach": coach_id, "room": classroom_id, "s": start_at, "e": end_at},
    ).mappings().all()
    return [dict(r) for r in rows]


def get_session(session: Session, session_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE OF x" if for_update else ""
    row = session.execute(text(f"{_SESSION_SELECT} WHERE x.id = :id{lock}"), {"id": session_id}).mappings().first()
    return dict(row) if row else None


def list_sessions(
    session: Session, *, status: str | None, date_from: date | None, date_to: date | None,
    course_id: int | None, now: datetime,
) -> list[dict]:
    where, params = [], {}
    if status == "open":
        where.append("x.status = 'open' AND x.end_at > :now")
        params["now"] = now
    elif status == "cancelled":
        where.append("x.status = 'cancelled'")
    elif status == "ended":
        where.append("x.status = 'open' AND x.end_at <= :now")
        params["now"] = now
    if date_from is not None:
        where.append("x.session_date >= :d_from")
        params["d_from"] = date_from
    if date_to is not None:
        where.append("x.session_date <= :d_to")
        params["d_to"] = date_to
    if course_id is not None:
        where.append("x.course_id = :cid")
        params["cid"] = course_id
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    rows = session.execute(text(f"{_COUNTS_SELECT}{clause} ORDER BY x.start_at, x.id"), params).mappings().all()
    return [dict(r) for r in rows]


# 管理分支：場次加上報名、候補、待繳費人數與已報名者已付金額加總（停課確認對話用）
_COUNTS_SELECT = (
    "SELECT x.id, x.course_id, c.name AS course_name, x.coach_id, k.name AS coach_name, "
    "x.classroom_id, v.name AS classroom_name, x.session_date, x.start_at, x.end_at, x.status, "
    "COALESCE(e.enrolled_count, 0) AS enrolled_count, COALESCE(e.waitlist_count, 0) AS waitlist_count, "
    "COALESCE(e.pending_count, 0) AS pending_count, COALESCE(e.refundable_total, 0) AS refundable_total "
    "FROM course_session x JOIN course c ON c.id = x.course_id "
    "JOIN staff k ON k.id = x.coach_id JOIN venue v ON v.id = x.classroom_id "
    "LEFT JOIN LATERAL ("
    "  SELECT count(*) FILTER (WHERE status = 'enrolled') AS enrolled_count, "
    "         count(*) FILTER (WHERE status = 'waitlisted') AS waitlist_count, "
    "         count(*) FILTER (WHERE status = 'pending_payment') AS pending_count, "
    "         COALESCE(sum(amount_payable) FILTER (WHERE status = 'enrolled'), 0) AS refundable_total "
    "  FROM enrollment WHERE session_id = x.id) e ON true"
)


def list_open_sessions_for_member(session: Session, now: datetime, cutoff_hours: int) -> list[dict]:
    """會員可報名的場次：課程上架、場次 open、尚未開始；附課程價格與剩餘名額。

    剩餘名額＝名額 − 占用（enrolled＋attended＋absent＋pending_payment）− 有效候補（未到截止的 waitlisted，Story 8.6 空位保留給候補），最低 0。"""
    rows = session.execute(
        text(
            "SELECT x.id, x.course_id, c.name AS course_name, x.coach_id, k.name AS coach_name, "
            "x.classroom_id, v.name AS classroom_name, x.session_date, x.start_at, x.end_at, x.status, "
            "c.price, GREATEST(c.seat_limit - COALESCE(o.occupied, 0) - COALESCE(o.waiting, 0), 0) AS remaining_seats "
            "FROM course_session x JOIN course c ON c.id = x.course_id "
            "JOIN staff k ON k.id = x.coach_id JOIN venue v ON v.id = x.classroom_id "
            "LEFT JOIN LATERAL (SELECT "
            "  count(*) FILTER (WHERE status IN ('enrolled','attended','absent','pending_payment')) AS occupied, "
            "  CASE WHEN x.start_at - make_interval(hours => :h) > :now "
            "    THEN count(*) FILTER (WHERE status = 'waitlisted') ELSE 0 END AS waiting "
            "  FROM enrollment WHERE session_id = x.id) o ON true "
            "WHERE c.status = 'active' AND x.status = 'open' AND x.start_at > :now ORDER BY x.start_at, x.id"
        ),
        {"now": now, "h": cutoff_hours},
    ).mappings().all()
    return [dict(r) for r in rows]


def get_session_for_enroll(session: Session, session_id: int, *, for_update: bool = False) -> dict | None:
    """報名用：場次＋課程狀態、價格、名額與名稱。`for_update` 只鎖場次列。"""
    lock = " FOR UPDATE OF x" if for_update else ""
    row = session.execute(
        text(
            "SELECT x.id, x.course_id, x.status, x.start_at, c.name AS course_name, c.status AS course_status, "
            "c.price, c.seat_limit FROM course_session x JOIN course c ON c.id = x.course_id "
            f"WHERE x.id = :id{lock}"
        ),
        {"id": session_id},
    ).mappings().first()
    return dict(row) if row else None


def count_occupied(session: Session, session_id: int) -> int:
    return session.execute(
        text(
            "SELECT count(*) FROM enrollment WHERE session_id = :s "
            "AND status IN ('enrolled','attended','absent','pending_payment')"
        ),
        {"s": session_id},
    ).scalar_one()


def count_waitlisted(session: Session, session_id: int) -> int:
    return session.execute(
        text("SELECT count(*) FROM enrollment WHERE session_id = :s AND status = 'waitlisted'"), {"s": session_id}
    ).scalar_one()


def has_active_enrollment(session: Session, member_id: int, session_id: int) -> bool:
    """會員在這場次「報過名且未取消」（含已點名的 attended／absent），用於報名與加入候補前擋重複。

    與 `list_active_enrollments` 用途不同：那個供停課取消、退款，不可包含已點名者。"""
    return bool(
        session.execute(
            text(
                "SELECT 1 FROM enrollment WHERE member_id = :m AND session_id = :s "
                "AND status IN ('enrolled','waitlisted','pending_payment','attended','absent')"
            ),
            {"m": member_id, "s": session_id},
        ).first()
    )


def insert_enrollment(
    session: Session, member_id: int, session_id: int, status: str, amount: int | None, now: datetime
) -> int | None:
    """寫入報名；違反 `uq_enrollment_active`（savepoint 已回滾）回 None。"""
    try:
        with session.begin_nested():
            return session.execute(
                text(
                    "INSERT INTO enrollment (member_id, session_id, status, enrolled_at, amount_payable) "
                    "VALUES (:m, :s, :st, :now, :amt) RETURNING id"
                ),
                {"m": member_id, "s": session_id, "st": status, "now": now, "amt": amount},
            ).scalar_one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_enrollment_active":
            return None
        raise


def get_enrollment(session: Session, enrollment_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE" if for_update else ""
    row = session.execute(
        text(
            "SELECT id, member_id, session_id, status, amount_payable, payment_deadline "
            f"FROM enrollment WHERE id = :id{lock}"
        ),
        {"id": enrollment_id},
    ).mappings().first()
    return dict(row) if row else None


def list_active_enrollments(session: Session, session_id: int, *, for_update: bool = False) -> list[dict]:
    """場次的有效報名（enrolled／waitlisted／pending_payment），依 member_id、id 排序。"""
    lock = " FOR UPDATE" if for_update else ""
    rows = session.execute(
        text(
            "SELECT id, member_id, status, amount_payable FROM enrollment WHERE session_id = :s "
            f"AND status IN ('enrolled','waitlisted','pending_payment') ORDER BY member_id, id{lock}"
        ),
        {"s": session_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def cancel_enrollment(session: Session, enrollment_id: int) -> None:
    session.execute(text("UPDATE enrollment SET status = 'cancelled' WHERE id = :id"), {"id": enrollment_id})


def cancel_session(session: Session, session_id: int) -> None:
    session.execute(text("UPDATE course_session SET status = 'cancelled' WHERE id = :id"), {"id": session_id})


def waitlist_position(session: Session, enrollment_id: int) -> int | None:
    """候補順位（派生值）：同場次 `waitlisted` 依 (enrolled_at, id) 排序的名次；不在候補中回 None。"""
    return session.execute(
        text(
            "SELECT rn FROM (SELECT id, row_number() OVER (ORDER BY enrolled_at, id) AS rn FROM enrollment "
            "WHERE status = 'waitlisted' AND session_id = (SELECT session_id FROM enrollment WHERE id = :id)) t "
            "WHERE id = :id"
        ),
        {"id": enrollment_id},
    ).scalar_one_or_none()


def my_waitlist_positions(session: Session, member_id: int, session_ids: list[int]) -> dict[int, int]:
    """本人在各場次的候補順位 {session_id: position}（只含候補中的）。"""
    if not session_ids:
        return {}
    rows = session.execute(
        text(
            "SELECT session_id, rn FROM (SELECT session_id, member_id, "
            "row_number() OVER (PARTITION BY session_id ORDER BY enrolled_at, id) AS rn FROM enrollment "
            "WHERE status = 'waitlisted' AND session_id = ANY(:ids)) t WHERE member_id = :m"
        ),
        {"m": member_id, "ids": session_ids},
    ).all()
    return {r[0]: r[1] for r in rows}


def find_due_waitlist(session: Session, now: datetime, cutoff_hours: int) -> list[int]:
    """已到候補截止（開始前 cutoff 小時，含剛好）的 `waitlisted` 報名 id；不持鎖。"""
    rows = session.execute(
        text(
            "SELECT e.id FROM enrollment e JOIN course_session x ON x.id = e.session_id "
            "WHERE e.status = 'waitlisted' AND x.start_at - make_interval(hours => :h) <= :now ORDER BY e.id"
        ),
        {"h": cutoff_hours, "now": now},
    ).all()
    return [r[0] for r in rows]


def lock_due_waitlisted(session: Session, enrollment_id: int, now: datetime, cutoff_hours: int) -> dict | None:
    """鎖內重查：仍是 `waitlisted` 且已到截止；FOR UPDATE SKIP LOCKED，查不到（已處理或被鎖）回 None。"""
    row = session.execute(
        text(
            "SELECT e.id, e.member_id, e.session_id FROM enrollment e JOIN course_session x ON x.id = e.session_id "
            "WHERE e.id = :id AND e.status = 'waitlisted' AND x.start_at - make_interval(hours => :h) <= :now "
            "FOR UPDATE OF e SKIP LOCKED"
        ),
        {"id": enrollment_id, "h": cutoff_hours, "now": now},
    ).mappings().first()
    return dict(row) if row else None


def my_active_enrollment_statuses(session: Session, member_id: int, session_ids: list[int]) -> dict[int, str]:
    """本人在這些場次「報過名且未取消」（含已點名的 attended／absent）的 {場次 id: 報名狀態}，
    供課程清單 `already_enrolled` 與 `my_enrollment_status`（`uq_enrollment_active` 保證每場次至多一筆）。

    與 `list_active_enrollments` 用途不同（那個供停課取消、退款，不含已點名者）。"""
    if not session_ids:
        return {}
    rows = session.execute(
        text(
            "SELECT session_id, status FROM enrollment WHERE member_id = :m AND session_id = ANY(:ids) "
            "AND status IN ('enrolled','waitlisted','pending_payment','attended','absent')"
        ),
        {"m": member_id, "ids": session_ids},
    ).all()
    return {r[0]: r[1] for r in rows}


def list_waitlisted_member_ids(session: Session, session_id: int) -> list[int]:
    """場次候補中的會員 id（不上鎖，供先鎖會員用）。"""
    rows = session.execute(
        text("SELECT DISTINCT member_id FROM enrollment WHERE session_id = :s AND status = 'waitlisted'"),
        {"s": session_id},
    ).all()
    return [r[0] for r in rows]


def first_waitlisted(session: Session, session_id: int) -> dict | None:
    """候補第 1 位（`(enrolled_at, id)` 最小），鎖報名列；沒有候補回 None。呼叫端須已鎖場次。"""
    row = session.execute(
        text(
            "SELECT id, member_id FROM enrollment WHERE session_id = :s AND status = 'waitlisted' "
            "ORDER BY enrolled_at, id LIMIT 1 FOR UPDATE"
        ),
        {"s": session_id},
    ).mappings().first()
    return dict(row) if row else None


def promote_enrollment(session: Session, enrollment_id: int, deadline: datetime, amount: int) -> None:
    """候補 → 待繳費（保留名額、限時付款）。"""
    session.execute(
        text(
            "UPDATE enrollment SET status = 'pending_payment', payment_deadline = :d, amount_payable = :a "
            "WHERE id = :id"
        ),
        {"id": enrollment_id, "d": deadline, "a": amount},
    )


def mark_enrolled(session: Session, enrollment_id: int) -> None:
    session.execute(text("UPDATE enrollment SET status = 'enrolled' WHERE id = :id"), {"id": enrollment_id})


def find_due_pending(session: Session, now: datetime) -> list[int]:
    """繳費期限已到（含剛好）的 `pending_payment` 報名 id；不持鎖。"""
    rows = session.execute(
        text(
            "SELECT id FROM enrollment WHERE status = 'pending_payment' AND payment_deadline <= :now "
            "ORDER BY payment_deadline, id"
        ),
        {"now": now},
    ).all()
    return [r[0] for r in rows]


def lock_expired_pending(session: Session, enrollment_id: int, now: datetime) -> dict | None:
    """鎖內重查：仍是 `pending_payment` 且已逾期；FOR UPDATE SKIP LOCKED，查不到回 None。"""
    row = session.execute(
        text(
            "SELECT id, member_id, session_id FROM enrollment WHERE id = :id AND status = 'pending_payment' "
            "AND payment_deadline <= :now FOR UPDATE SKIP LOCKED"
        ),
        {"id": enrollment_id, "now": now},
    ).mappings().first()
    return dict(row) if row else None


def find_sessions_to_promote(session: Session, now: datetime, cutoff_hours: int) -> list[int]:
    """開放、未到候補截止、有候補且有空位的場次 id；不持鎖。"""
    rows = session.execute(
        text(
            "SELECT x.id FROM course_session x JOIN course c ON c.id = x.course_id "
            "WHERE x.status = 'open' AND x.start_at - make_interval(hours => :h) > :now "
            "AND EXISTS (SELECT 1 FROM enrollment w WHERE w.session_id = x.id AND w.status = 'waitlisted') "
            "AND c.seat_limit > (SELECT count(*) FROM enrollment o WHERE o.session_id = x.id "
            "  AND o.status IN ('enrolled','attended','absent','pending_payment')) "
            "ORDER BY x.start_at, x.id"
        ),
        {"h": cutoff_hours, "now": now},
    ).all()
    return [r[0] for r in rows]


def list_coach_sessions(session: Session, coach_id: int, today: date) -> list[dict]:
    """教練的課表：本人授課、open、日期不早於 today 的場次，附已報名（enrolled／attended／absent）、名額與候補人數。"""
    rows = session.execute(
        text(
            "SELECT x.id, x.course_id, c.name AS course_name, x.classroom_id, v.name AS classroom_name, "
            "x.session_date, x.start_at, x.end_at, x.status, c.seat_limit, "
            "COALESCE(e.enrolled_count, 0) AS enrolled_count, COALESCE(e.waitlist_count, 0) AS waitlist_count "
            "FROM course_session x JOIN course c ON c.id = x.course_id JOIN venue v ON v.id = x.classroom_id "
            "LEFT JOIN LATERAL ("
            "  SELECT count(*) FILTER (WHERE status IN ('enrolled','attended','absent')) AS enrolled_count, "
            "         count(*) FILTER (WHERE status = 'waitlisted') AS waitlist_count "
            "  FROM enrollment WHERE session_id = x.id) e ON true "
            "WHERE x.coach_id = :coach AND x.status = 'open' AND x.session_date >= :today ORDER BY x.start_at, x.id"
        ),
        {"coach": coach_id, "today": today},
    ).mappings().all()
    return [dict(r) for r in rows]


def list_roster(session: Session, session_id: int) -> list[dict]:
    """名單：已報名、已出席、缺席的報名（不含待繳費、候補、已取消）。"""
    rows = session.execute(
        text(
            "SELECT id AS enrollment_id, member_id, status FROM enrollment "
            "WHERE session_id = :s AND status IN ('enrolled','attended','absent') ORDER BY id"
        ),
        {"s": session_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def list_enrollments_by_ids(session: Session, ids: list[int], *, for_update: bool = False) -> list[dict]:
    """依報名 id 取列（點名用），依 id 排序；`for_update` 鎖報名列。"""
    lock = " FOR UPDATE" if for_update else ""
    rows = session.execute(
        text(f"SELECT id, member_id, session_id, status FROM enrollment WHERE id = ANY(:ids) ORDER BY id{lock}"),
        {"ids": ids},
    ).mappings().all()
    return [dict(r) for r in rows]


def set_enrollment_status(session: Session, enrollment_id: int, status: str) -> None:
    session.execute(text("UPDATE enrollment SET status = :st WHERE id = :id"), {"st": status, "id": enrollment_id})


def list_member_enrollments(session: Session, member_id: int) -> list[dict]:
    """會員本人的報名（含各狀態），依場次開始時間由新到舊。"""
    rows = session.execute(
        text(
            "SELECT e.id, e.status, e.amount_payable, e.payment_deadline, e.session_id, c.name AS course_name, "
            "v.name AS classroom_name, k.name AS coach_name, x.session_date, x.start_at, x.end_at, x.status AS session_status "
            "FROM enrollment e JOIN course_session x ON x.id = e.session_id JOIN course c ON c.id = x.course_id "
            "JOIN staff k ON k.id = x.coach_id JOIN venue v ON v.id = x.classroom_id "
            "WHERE e.member_id = :m ORDER BY x.start_at DESC, e.id DESC"
        ),
        {"m": member_id},
    ).mappings().all()
    return [dict(r) for r in rows]
