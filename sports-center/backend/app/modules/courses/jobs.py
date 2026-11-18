"""候補截止 job（Story 8.4，AD-5）：開始前 `waitlist_cutoff_hours` 小時（含剛好）仍候補者自動取消並通知。"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modules.courses import repository as repo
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
