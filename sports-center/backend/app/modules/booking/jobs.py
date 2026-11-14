"""待繳費逾時自動取消 job（Story 4.8，AD-5）。逾時取消不記違規（R16），不呼叫 compliance。"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.modules.booking import repository as repo
from app.modules.identity import public as identity
from app.modules.venues import public as venues
from app.platform.scheduler import Job
from app.platform.uow import UnitOfWork


def find_due(session: Session, now: datetime) -> list[int]:
    return repo.list_expired_pending_ids(session, now)


def handle(session: Session, reservation_id: int, now: datetime) -> None:
    """鎖順序 member → venue → reservation（與建立預約、付款一致）；鎖內重查，已處理或被鎖就略過。"""
    uow = UnitOfWork(session, now)
    # 先不加鎖取 member_id／venue_id，才能依固定順序上鎖；真正的判斷在下方 lock_expired_pending 鎖內重查
    peek = repo.get_reservation(session, reservation_id)
    if peek is None or peek["status"] != "pending_payment":
        return
    identity.lock_member(uow, peek["member_id"])
    venues.get_venue(uow, peek["venue_id"], for_update=True)
    locked = repo.lock_expired_pending(session, reservation_id, now)
    if locked is None:
        return
    repo.cancel_for_timeout(session, locked["id"])


EXPIRE_JOB = Job("expire_pending_reservations", find_due, handle)


def find_finished(session: Session, now: datetime) -> list[int]:
    return repo.list_finished_in_use_ids(session, now)


def handle_finished(session: Session, reservation_id: int, now: datetime) -> None:
    """使用中到結束時間改為已完成（Story 4.9）；鎖內重查，已處理或被鎖就略過，冪等。completed 仍占時段（EXCLUDE 已涵蓋）。"""
    repo.complete_if_finished(session, reservation_id, now)


COMPLETE_JOB = Job("complete_finished_reservations", find_finished, handle_finished)
