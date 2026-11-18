"""未到場判定 job（Story 7.1，AD-5）。放在獨立檔：`jobs.py` 維持不 import compliance（R16 的靜態檢查）。"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.domain.reservation_rules import is_checkin_expired
from app.modules.booking import repository as repo
from app.modules.compliance import public as compliance
from app.modules.identity import public as identity
from app.modules.venues import public as venues
from app.platform.rule_params import RuleParams
from app.platform.scheduler import Job
from app.platform.uow import UnitOfWork


def find_due(session: Session, now: datetime) -> list[int]:
    """已確認、已開始且點交時間已過的預約 id；不持鎖。窗內的不列入（processed 才不會誤計）。"""
    minutes = int(RuleParams(session).get("checkin_window_minutes"))
    return [r["id"] for r in repo.list_confirmed_started(session, now) if is_checkin_expired(r["start_at"], now, minutes)]


def handle(session: Session, reservation_id: int, now: datetime) -> None:
    """鎖順序 member → venue → reservation（與點交、付款一致）；鎖內重查仍是 confirmed 且點交時間已過，不符就返回。"""
    uow = UnitOfWork(session, now)
    # 先不加鎖取 member_id／venue_id，才能依固定順序上鎖；真正的判斷在鎖內重查
    peek = repo.get_reservation(session, reservation_id)
    if peek is None or peek["status"] != "confirmed":
        return
    identity.lock_member(uow, peek["member_id"])
    venue = venues.get_venue(uow, peek["venue_id"], for_update=True)
    locked = repo.lock_confirmed(session, reservation_id)
    if locked is None or venue is None:
        return
    if not is_checkin_expired(locked["start_at"], now, int(uow.rules.get("checkin_window_minutes"))):
        return
    if not repo.mark_no_show(session, reservation_id):  # 已鎖列，正常不會發生
        return
    compliance.record_violation(
        uow, locked["member_id"], "reservation", reservation_id, "no_show", now,
        source_name=venue["name"], occurred_at=locked["start_at"],
    )


NO_SHOW_JOB = Job("mark_no_show", find_due, handle)
