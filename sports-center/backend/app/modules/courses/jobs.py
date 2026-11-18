"""課程排程 job（AD-5）：候補截止（Story 8.4）、待繳費逾期與遞補補掃（Story 8.6）。"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modules.courses import repository as repo
from app.modules.courses.service import lock_waitlist_members, promote_waitlist
from app.modules.identity import public as identity
from app.platform.rule_params import RuleParams
from app.platform.scheduler import Job
from app.platform.uow import UnitOfWork


def find_due(session: Session, now: datetime) -> list[int]:
    """到期的候補報名 id；不持鎖。截止小時讀規則參數。"""
    return repo.find_due_waitlist(session, now, int(RuleParams(session).get("waitlist_cutoff_hours")))


def handle(session: Session, enrollment_id: int, now: datetime) -> None:
    """鎖順序 member → course_session → enrollment；鎖內重查仍是 waitlisted 且已到截止，否則返回（冪等）。
    不退款（候補未付款）、不記違規。"""
    uow = UnitOfWork(session, now)
    peek = repo.get_enrollment(session, enrollment_id)  # 無鎖：只為取得上鎖順序所需的 id
    if peek is None or peek["status"] != "waitlisted":
        return
    identity.lock_member(uow, peek["member_id"])
    s = repo.get_session_for_enroll(session, peek["session_id"], for_update=True)
    locked = repo.lock_due_waitlisted(session, enrollment_id, now, int(uow.rules.get("waitlist_cutoff_hours")))
    if locked is None or s is None:
        return
    repo.cancel_enrollment(session, enrollment_id)
    uow.notifier.notify(
        uow, locked["member_id"], "waitlist_cancelled",
        {"course_name": s["course_name"], "session_start": s["start_at"]},
    )


WAITLIST_CUTOFF_JOB = Job("cancel_waitlist_at_cutoff", find_due, handle)


def find_due_pending(session: Session, now: datetime) -> list[int]:
    return repo.find_due_pending(session, now)


def handle_expired(session: Session, enrollment_id: int, now: datetime) -> None:
    """待繳費逾期（Story 8.6）：鎖順序 member → course_session → enrollment（先 `lock_waitlist_members`，再鎖場次）；
    鎖內重查仍是 pending_payment 且 `payment_deadline <= now`，否則返回（冪等）。→ `cancelled`、通知 `promotion_expired`、不記點，
    同交易遞補（`promote_waitlist` 自行判斷是否已過候補截止）。"""
    uow = UnitOfWork(session, now)
    peek = repo.get_enrollment(session, enrollment_id)
    if peek is None or peek["status"] != "pending_payment":
        return
    locked_members = lock_waitlist_members(uow, peek["session_id"], {peek["member_id"]})
    s = repo.get_session_for_enroll(session, peek["session_id"], for_update=True)
    locked = repo.lock_expired_pending(session, enrollment_id, now)
    if locked is None or s is None:
        return
    repo.cancel_enrollment(session, enrollment_id)
    uow.notifier.notify(
        uow, locked["member_id"], "promotion_expired",
        {"course_name": s["course_name"], "session_start": s["start_at"]},
    )
    promote_waitlist(uow, peek["session_id"], locked_members)


EXPIRE_PENDING_JOB = Job("expire_pending_enrollments", find_due_pending, handle_expired)


def find_sessions(session: Session, now: datetime) -> list[int]:
    return repo.find_sessions_to_promote(session, now, int(RuleParams(session).get("waitlist_cutoff_hours")))


def handle_sweep(session: Session, session_id: int, now: datetime) -> None:
    """補掃遞補（Story 8.6）：涵蓋調高 `seat_limit`、截止 job 空檔等沒有「取消」事件觸發遞補的情境。
    先鎖候補會員、再鎖場次，鎖內由 `promote_waitlist` 重查空位與截止（冪等）。"""
    uow = UnitOfWork(session, now)
    locked_members = lock_waitlist_members(uow, session_id)
    if repo.get_session_for_enroll(session, session_id, for_update=True) is None:
        return
    promote_waitlist(uow, session_id, locked_members)


PROMOTE_SWEEP_JOB = Job("promote_waitlist_sweep", find_sessions, handle_sweep)
