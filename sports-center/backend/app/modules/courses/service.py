"""課程維護與報名的入口 Service（Story 8.1～8.3）。"""
from zoneinfo import ZoneInfo

from datetime import date, timedelta

from sqlalchemy import Engine

from app.modules.courses import repository as repo
from app.domain.refund import session_refund
from app.domain.reservation_rules import to_taipei
from app.domain.time_slots import within_venue_hours
from app.modules.courses.schemas import CourseCreate, CourseUpdate, SessionCreate
from app.modules.courses.payable import lock_and_check_enrollable, member_amount
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import public as venues
from app.platform.auth import Principal
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.ownership import ensure_self
from app.platform.permissions import allows
from app.platform.uow import UnitOfWork, open_uow

_TAIPEI = ZoneInfo("Asia/Taipei")


def _check_coach(uow: UnitOfWork, coach_id: int) -> None:
    coach = identity.get_staff_brief(uow, coach_id)
    if coach is None or coach["role"] != "coach" or coach["status"] != "active":
        raise DomainError("INVALID_COACH")


def _get_classroom(uow: UnitOfWork, classroom_id: int) -> dict:
    """教室須存在且為課程制（`usage_mode=course`）。教室狀態（維修／停用）不擋。"""
    venue = venues.get_venue(uow, classroom_id)
    if venue is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "classroom_id", "reason": "教室不存在"}]})
    if venue["usage_mode"] != "course":
        raise DomainError("COURSE_VENUE_NOT_CLASSROOM")
    return venue


def _check_seat_limit(seat_limit: int, classroom: dict) -> None:
    if seat_limit > classroom["capacity"]:
        raise DomainError("SEAT_LIMIT_EXCEEDS_CAPACITY")


def list_courses(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repo.list_courses(uow.session)


def create_course(engine: Engine, clock: Clock, data: CourseCreate) -> dict:
    values = data.model_dump()
    with open_uow(engine, clock) as uow:
        _check_coach(uow, values["coach_id"])
        classroom = _get_classroom(uow, values["classroom_id"])
        _check_seat_limit(values["seat_limit"], classroom)
        new_id = repo.insert_course(uow.session, values, uow.now)
        return repo.get_course(uow.session, new_id)


def _conflict_details(uow: UnitOfWork, course_id: int, coach_id: int, classroom_id: int) -> dict:
    items = repo.find_conflicts(uow.session, course_id, coach_id, classroom_id, uow.now)
    return {
        "context": "course_update",
        "sessions": [
            {
                "id": r["id"],
                "course_id": r["course_id"],
                "course_name": r["course_name"],
                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                "reason": r["reason"],
            }
            for r in items
        ],
    }


def update_course(engine: Engine, clock: Clock, course_id: int, data: CourseUpdate) -> dict:
    """先鎖課程列，再以合併後的值檢查；改教練或教室時同交易同步未來 open 場次，衝突整筆拒絕。

    教練、教室只在「有改」時才檢查（避免教練日後停用，改價格也被擋）；名額在名額或教室有改時檢查。
    """
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        current = repo.get_course(uow.session, course_id, for_update=True)
        if current is None:
            raise DomainError("NOT_FOUND")
        after = {**current, **changes}
        if "coach_id" in changes:
            _check_coach(uow, after["coach_id"])
        if "classroom_id" in changes:
            classroom = _get_classroom(uow, after["classroom_id"])
        else:
            classroom = venues.get_venue(uow, after["classroom_id"])
        if "classroom_id" in changes or "seat_limit" in changes:
            _check_seat_limit(after["seat_limit"], classroom)
        repo.update_course(uow.session, course_id, changes)
        if after["coach_id"] != current["coach_id"] or after["classroom_id"] != current["classroom_id"]:
            if not repo.sync_future_sessions(uow.session, course_id, after["coach_id"], after["classroom_id"], uow.now):
                raise DomainError(
                    "COURSE_SCHEDULE_CONFLICT",
                    _conflict_details(uow, course_id, after["coach_id"], after["classroom_id"]),
                )
        return repo.get_course(uow.session, course_id)


def _overlap_details(uow: UnitOfWork, coach_id: int, classroom_id: int, start_at, end_at) -> dict:
    """排定場次衝突：不帶 `context`（前端用「請調整場次時間後再儲存。」）。"""
    items = repo.find_overlaps(uow.session, coach_id, classroom_id, start_at, end_at)
    return {
        "sessions": [
            {
                "id": r["id"],
                "course_id": r["course_id"],
                "course_name": r["course_name"],
                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                "reason": r["reason"],
            }
            for r in items
        ]
    }


def create_session(engine: Engine, clock: Clock, course_id: int, data: SessionCreate) -> dict:
    """先鎖課程列（與 PATCH /courses 同序），檢查營業時間與是否已過去，再寫入；EXCLUDE 違反轉 409。"""
    start, end = to_taipei(data.start_at), to_taipei(data.end_at)
    if end <= start:  # schema 驗證在一方無時區時會略過比較，換算成台北時間後再擋一次
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "end_at", "reason": "結束時間須晚於開始時間"}]})
    with open_uow(engine, clock) as uow:
        course = repo.get_course(uow.session, course_id, for_update=True)
        if course is None:
            raise DomainError("NOT_FOUND")
        room = venues.get_venue(uow, course["classroom_id"])
        within_venue_hours(start, end, room["open_time"], room["close_time"])
        if start <= uow.now:
            raise DomainError("SLOT_IN_PAST")
        new_id = repo.insert_session(uow.session, course, start.date(), start, end, uow.now)
        if new_id is None:
            raise DomainError(
                "COURSE_SCHEDULE_CONFLICT",
                _overlap_details(uow, course["coach_id"], course["classroom_id"], start, end),
            )
        return repo.get_session(uow.session, new_id)


def list_sessions(
    engine: Engine, clock: Clock, principal: Principal, *, status: str | None, date_from: date | None,
    date_to: date | None, course_id: int | None,
) -> list[dict]:
    """依身分分流（只用 `allows()`）：manage_course 看全部並附人數；會員只看可報名的場次，篩選參數無效、不回人數。"""
    with open_uow(engine, clock) as uow:
        if allows(principal, "manage_course"):
            return repo.list_sessions(
                uow.session, status=status, date_from=date_from, date_to=date_to, course_id=course_id, now=uow.now
            )
        if not allows(principal, "enroll"):
            raise DomainError("FORBIDDEN")
        items = repo.list_open_sessions_for_member(uow.session, uow.now)
        cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
        positions = repo.my_waitlist_positions(uow.session, principal.id, [r["id"] for r in items])
        mine = repo.my_active_session_ids(uow.session, principal.id, [r["id"] for r in items])
        for r in items:
            r["amount_payable"] = member_amount(uow, principal.id, r.pop("price"))
            r["already_enrolled"] = r["id"] in mine
            r["waitlist_open"] = r["remaining_seats"] == 0 and r["start_at"] - uow.now > timedelta(hours=cutoff)
            r["my_waitlist_position"] = positions.get(r["id"])
            r["waitlist_cutoff_hours"] = cutoff
        return items


def join_waitlist(engine: Engine, clock: Clock, principal: Principal, session_id: int) -> dict:
    """額滿時加入候補（不付款）。前段檢查與付款報名共用；有名額 → `SESSION_NOT_FULL`；
    距開始 <= 截止小時（含剛好）→ `WAITLIST_CLOSED`。"""
    with open_uow(engine, clock) as uow:
        member_id, s = lock_and_check_enrollable(uow, principal, session_id)
        if repo.count_occupied(uow.session, session_id) < s["seat_limit"]:
            raise DomainError("SESSION_NOT_FULL")
        cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
        if s["start_at"] - uow.now <= timedelta(hours=cutoff):
            raise DomainError("WAITLIST_CLOSED", {"waitlist_cutoff_hours": cutoff})
        new_id = repo.insert_enrollment(uow.session, member_id, session_id, "waitlisted", None, uow.now)
        if new_id is None:  # partial unique 為最終防線
            raise DomainError("ALREADY_ENROLLED")
        return {
            "enrollment_id": new_id, "session_id": session_id, "status": "waitlisted",
            "position": repo.waitlist_position(uow.session, new_id),
        }


def cancel_enrollment(engine: Engine, clock: Clock, principal: Principal, enrollment_id: int) -> dict:
    """會員取消自己的報名（Story 8.5）。路由已擋掉無 `enroll` 者（員工 403、訪客 401）。

    他人的報名 404（先於任何鎖）；鎖順序 member → course_session → enrollment（與報名、停課一致）。
    鎖完才判定：狀態不是有效報名 → `ENROLLMENT_NOT_CANCELLABLE`（先於已開始，`attended`／`absent` 必然已開始）；
    場次已開始 → `SESSION_STARTED`。`enrolled` 依 `session_cancel_refund_hours_before` 全額或不退款，取消與退款同一交易。
    重送時狀態已是 `cancelled`，回 `ENROLLMENT_NOT_CANCELLABLE`，不另用 Idempotency-Key。停權中仍可取消。
    遞補（取消 `enrolled`／`pending_payment` 後）屬 Story 8.6，本函式尚未呼叫。
    """
    with open_uow(engine, clock) as uow:
        peek = repo.get_enrollment(uow.session, enrollment_id)
        if peek is None:
            raise DomainError("NOT_FOUND")
        ensure_self(principal, peek["member_id"])
        if not identity.lock_member(uow, peek["member_id"]):
            raise DomainError("NOT_FOUND")
        s = repo.get_session_for_enroll(uow.session, peek["session_id"], for_update=True)
        e = repo.get_enrollment(uow.session, enrollment_id, for_update=True)
        if s is None or e is None:
            raise DomainError("NOT_FOUND")
        if e["status"] not in ("enrolled", "waitlisted", "pending_payment"):
            raise DomainError("ENROLLMENT_NOT_CANCELLABLE", {"enrollment_status": e["status"]})
        if s["start_at"] <= uow.now:  # 剛好開始也算已開始
            raise DomainError("SESSION_STARTED")
        repo.cancel_enrollment(uow.session, enrollment_id)
        refund_amount = 0
        if e["status"] == "enrolled" and (e["amount_payable"] or 0) > 0:
            refund_amount = session_refund(
                e["amount_payable"], s["start_at"], uow.now, int(uow.rules.get("session_cancel_refund_hours_before"))
            )
            if refund_amount > 0:
                payments.refund(uow, principal, "enrollment", enrollment_id, refund_amount)
        return {"id": enrollment_id, "status": "cancelled", "refund_amount": refund_amount}


def _enrollment_counts(affected: list[dict]) -> dict:
    return {
        "enrolled_count": sum(1 for r in affected if r["status"] == "enrolled"),
        "waitlist_count": sum(1 for r in affected if r["status"] == "waitlisted"),
        "pending_count": sum(1 for r in affected if r["status"] == "pending_payment"),
    }


def cancel_session(engine: Engine, clock: Clock, principal: Principal, session_id: int) -> dict:
    """停課：場次 open → cancelled，同交易取消有效報名、`enrolled` 者全額退款、通知每位會員。

    鎖順序 member → course → session → enrollment（與報名、付款一致），一次影響多位會員照 6.4：
    ① 不上鎖讀出有效報名 → ② 依 member_id 升冪鎖會員 → ③ 鎖課程與場次 → ④ 鎖住後重讀 →
    ⑤ 出現第 ② 步沒鎖到的會員回 409 `SESSION_ENROLLMENT_CHANGED`（不在持有場次鎖時再鎖會員）→ ⑥ 逐筆取消、退款、通知。
    已開始的場次不可停課（避免對已上完的課退款）。任一步失敗整筆回滾。
    """
    with open_uow(engine, clock) as uow:
        found = repo.get_session(uow.session, session_id)
        if found is None:
            raise DomainError("NOT_FOUND")
        locked_members: set[int] = set()
        for member_id in sorted({r["member_id"] for r in repo.list_active_enrollments(uow.session, session_id)}):  # ①②
            identity.lock_member(uow, member_id)
            locked_members.add(member_id)
        repo.get_course(uow.session, found["course_id"], for_update=True)  # ③
        current = repo.get_session(uow.session, session_id, for_update=True)
        if current["status"] == "cancelled":
            raise DomainError("SESSION_ALREADY_CANCELLED")
        if current["start_at"] <= uow.now:
            raise DomainError("SESSION_STARTED")
        affected = repo.list_active_enrollments(uow.session, session_id, for_update=True)  # ④
        if {r["member_id"] for r in affected} - locked_members:  # ⑤
            raise DomainError("SESSION_ENROLLMENT_CHANGED", _enrollment_counts(affected))
        repo.cancel_session(uow.session, session_id)
        for r in affected:  # ⑥
            repo.cancel_enrollment(uow.session, r["id"])
            if r["status"] == "enrolled" and (r["amount_payable"] or 0) > 0:
                payments.refund(uow, principal, "enrollment", r["id"], r["amount_payable"])
            uow.notifier.notify(
                uow, r["member_id"], "session_cancelled",
                {"course_name": current["course_name"], "session_start": current["start_at"]},
            )
        return repo.get_session(uow.session, session_id)
