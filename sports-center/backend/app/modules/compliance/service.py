"""違規記點（Story 7.1）、點數與自動停權（Story 7.2）。"""
from datetime import date, datetime, timedelta

from app.modules.compliance import repository as repo
from app.modules.identity import public as identity
from app.platform.clock import taipei_date
from app.platform.errors import DomainError
from app.platform.uow import UnitOfWork

_SOURCE_TYPES = ("reservation", "enrollment")
_REASONS = ("no_show", "absent")


def points(uow: UnitOfWork, member_id: int) -> int:
    """會員目前點數（派生值）：只計最近一次未取消停權之後、未撤銷的違規。7.3、7.4 沿用這一份算法。"""
    return repo.count_points(uow.session, member_id)


def active_suspension(uow: UnitOfWork, member_id: int, today: date) -> dict | None:
    """`start_date ≤ today ≤ end_date` 且未取消的停權（含 `end_date`）；期滿自動解除，不靠排程。"""
    return repo.find_active_suspension(uow.session, member_id, today)


def assert_not_suspended(uow: UnitOfWork, member_id: int, today: date) -> None:
    """停權中拋 422 `SUSPENDED`（details.end_date 為 ISO 日期）。預約與（Epic 8）報名、候補呼叫。"""
    s = active_suspension(uow, member_id, today)
    if s is not None:
        raise DomainError("SUSPENDED", {"end_date": s["end_date"].isoformat()})


def _evaluate_suspension(uow: UnitOfWork, member_id: int) -> None:
    """點數達門檻且目前不在停權中，才建立停權並通知。呼叫端須已在會員鎖內（見 `record_violation`）。"""
    today = taipei_date(uow.now)
    if active_suspension(uow, member_id, today) is not None:
        return  # 停權中再記點：不延長、不新增停權列
    if points(uow, member_id) < int(uow.rules.get("suspension_threshold")):
        return
    end_date = today + timedelta(days=int(uow.rules.get("suspension_days")) - 1)  # 結束日含當天
    repo.insert_suspension(uow.session, member_id, today, end_date, uow.now)
    uow.notifier.notify(uow, member_id, "suspension_started", {"end_date": end_date})


def record_violation(
    uow: UnitOfWork,
    member_id: int,
    source_type: str,
    source_id: int,
    reason: str,
    now: datetime,
    source_name: str,
    occurred_at: datetime,
) -> int | None:
    """同交易寫入違規（1 點）、通知 `violation_recorded`，再呼叫停權判定。回傳違規 id。

    同來源已有未撤銷違規時被 partial unique 擋下：回 None，不重複記點、不通知。
    `source_name`、`occurred_at` 由呼叫端傳入（compliance 不能引用 booking，查不到場地名稱與預約時間）。
    呼叫端須已鎖住會員列；通知失敗會向上拋，由呼叫端的交易整筆回滾。
    `now` 必須等於 `uow.now`：違規 created_at 用 `now`、停權 created_at 用 `uow.now`，
    點數歸零靠「違規 created_at 大於停權 created_at」，兩者不同會靜默算錯點數，故不同就拋 ValueError。"""
    if now != uow.now:
        raise ValueError("違規時間必須與交易時間相同，點數歸零依賴兩者一致")
    if source_type not in _SOURCE_TYPES or reason not in _REASONS:
        raise ValueError("違規來源類型或原因不在允許的值內")
    identity.lock_member(uow, member_id)  # 鎖內判斷停權，並行達門檻只會有一筆停權（與呼叫端重複鎖無妨）
    vid = repo.insert_violation(uow.session, member_id, source_type, source_id, reason, now)
    if vid is None:
        return None
    payload = {
        "reason": reason,
        "source_name": source_name,
        "occurred_at": occurred_at,
        "total_points": points(uow, member_id),
    }
    uow.notifier.notify(uow, member_id, "violation_recorded", payload)
    _evaluate_suspension(uow, member_id)
    return vid
