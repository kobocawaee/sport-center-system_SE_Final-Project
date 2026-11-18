"""課程維護的入口 Service（Story 8.1）。"""
from zoneinfo import ZoneInfo

from datetime import date

from sqlalchemy import Engine

from app.modules.courses import repository as repo
from app.domain.reservation_rules import to_taipei
from app.domain.time_slots import within_venue_hours
from app.modules.courses.schemas import CourseCreate, CourseUpdate, SessionCreate
from app.modules.identity import public as identity
from app.modules.venues import public as venues
from app.platform.clock import Clock
from app.platform.errors import DomainError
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
    engine: Engine, clock: Clock, *, status: str | None, date_from: date | None, date_to: date | None,
    course_id: int | None,
) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repo.list_sessions(
            uow.session, status=status, date_from=date_from, date_to=date_to, course_id=course_id, now=uow.now
        )


def cancel_session(engine: Engine, clock: Clock, session_id: int) -> dict:
    """停課：場次 open → cancelled。鎖順序 course → session。

    報名取消、退款與通知待 enrollment（Story 8.3）存在後補，見 deferred-work。
    """
    with open_uow(engine, clock) as uow:
        found = repo.get_session(uow.session, session_id)
        if found is None:
            raise DomainError("NOT_FOUND")
        repo.get_course(uow.session, found["course_id"], for_update=True)
        current = repo.get_session(uow.session, session_id, for_update=True)
        if current["status"] == "cancelled":
            raise DomainError("SESSION_ALREADY_CANCELLED")
        repo.cancel_session(uow.session, session_id)
        return repo.get_session(uow.session, session_id)
