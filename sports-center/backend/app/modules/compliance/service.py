"""違規記點（Story 7.1）。"""
from datetime import datetime

from app.modules.compliance import repository as repo
from app.platform.uow import UnitOfWork

_SOURCE_TYPES = ("reservation", "enrollment")
_REASONS = ("no_show", "absent")


def _evaluate_suspension(uow: UnitOfWork, member_id: int) -> None:
    """停權判定：Story 7.2 實作。

    7.1 刻意什麼都不做（不可拋 NotImplementedError，否則每次記點都會失敗）。"""
    return None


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
    呼叫端須已鎖住會員列；通知失敗會向上拋，由呼叫端的交易整筆回滾。"""
    if source_type not in _SOURCE_TYPES or reason not in _REASONS:
        raise ValueError("違規來源類型或原因不在允許的值內")
    vid = repo.insert_violation(uow.session, member_id, source_type, source_id, reason, now)
    if vid is None:
        return None
    payload = {
        "reason": reason,
        "source_name": source_name,
        "occurred_at": occurred_at,
        "total_points": repo.count_active_violations(uow.session, member_id),
    }
    uow.notifier.notify(uow, member_id, "violation_recorded", payload)
    _evaluate_suspension(uow, member_id)
    return vid
