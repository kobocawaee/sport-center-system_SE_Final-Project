"""閉館自動離場 job（Story 5.8，AD-5、R15）。

對「入場日（台北）的閉館時間 ≤ now」且尚未離場的入場紀錄，補登離場；`exit_at` 為入場日的閉館時間
（不是 now），次數的加扣完全重用 `service.settle_exit`。結構比照 `booking/jobs.py` 的 EXPIRE_JOB。
"""
from datetime import date, datetime, time

from sqlalchemy.orm import Session

from app.modules.access import repository as repo
from app.modules.access.service import settle_exit
from app.modules.identity import public as identity
from app.modules.venues import public as venues
from app.platform.clock import TAIPEI, taipei_date
from app.platform.scheduler import Job
from app.platform.uow import UnitOfWork


def closing_at(entry_at: datetime, close_time: time) -> datetime:
    """入場日（台北）的閉館時間（aware datetime）；補跑時仍用入場日，不用執行當天。"""
    day: date = taipei_date(entry_at)
    return datetime.combine(day, close_time, tzinfo=TAIPEI)


def find_due(session: Session, now: datetime) -> list[int]:
    return repo.list_due_open_entry_ids(session, now)


def handle(session: Session, entry_id: int, now: datetime) -> None:
    """鎖順序 member → entry（SKIP LOCKED，鎖內重查）→ member_ticket，與 5.7 手動離場一致；不鎖 venue。
    已離場、被鎖住或閉館時間尚未到（venue 被改過）就略過，冪等。"""
    uow = UnitOfWork(session, now)
    # 先不加鎖取 member_id／venue_id，才能依固定順序上鎖；真正的判斷在下方鎖內重查
    peek = repo.peek_entry(session, entry_id)
    if peek is None or peek["exit_at"] is not None:
        return
    if not identity.lock_member(uow, peek["member_id"]):
        return
    entry = repo.lock_open_entry_by_id(session, entry_id)
    if entry is None:
        return
    venue = venues.get_venue(uow, peek["venue_id"])  # 不鎖：以執行時的 close_time 為準
    if venue is None:
        return
    exit_at = closing_at(entry["entry_at"], venue["close_time"])
    if exit_at > now:
        return
    settle_exit(uow, entry, exit_at)  # 閉館時間早於 entry_at 時由 settle_exit 取 entry_at


AUTO_EXIT_JOB = Job("auto_exit_at_closing", find_due, handle)
