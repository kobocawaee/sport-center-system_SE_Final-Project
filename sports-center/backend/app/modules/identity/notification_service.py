"""站內通知（FR 1.9）。`NotificationService` 實作 platform 的 `Notifier` 協定。

- `notify` 只在傳入的 `uow` 內寫入，不開交易、不 commit：業務回滾時通知一併消失。
- 內文是事件當下保存的文字（只寫時間點、不放剩餘時間）；各事件的 payload 欄位見
  `_bmad-output/implementation-artifacts/spec-2-9-站內通知.md` 的 Design Notes。
- 未登錄的 event_type、payload 缺欄位或型別不符一律拋 `ValueError`，錯誤訊息不含 payload 的值。
"""
from collections.abc import Callable
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.modules.identity import notification_repository as repo
from app.platform.clock import Clock
from app.platform.uow import UnitOfWork, open_uow

_TAIPEI = ZoneInfo("Asia/Taipei")
LIST_LIMIT = 200  # 暫不分頁：只回最新 200 則（見 deferred-work）

_VENUE_REASONS = {"maintenance": "維修中", "disabled": "停用"}
_VIOLATION_REASONS = {"no_show": "未到場", "absent": "缺席"}


def _dt(payload: dict[str, Any], key: str) -> str:
    v = payload[key]
    if not isinstance(v, datetime) or v.tzinfo is None:
        raise ValueError(f"payload 欄位 {key} 須為帶時區的 datetime")
    return v.astimezone(_TAIPEI).strftime("%Y/%m/%d %H:%M")


def _date(payload: dict[str, Any], key: str) -> str:
    v = payload[key]
    if not isinstance(v, date) or isinstance(v, datetime):
        raise ValueError(f"payload 欄位 {key} 須為 date")
    return v.strftime("%Y/%m/%d")


def _str(payload: dict[str, Any], key: str) -> str:
    v = payload[key]
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"payload 欄位 {key} 須為非空字串")
    return v.strip()


def _choice(payload: dict[str, Any], key: str, mapping: dict[str, str]) -> str:
    v = payload[key]
    if not isinstance(v, str) or v not in mapping:
        raise ValueError(f"payload 欄位 {key} 不在允許的值內")
    return mapping[v]


def _waitlist_promoted(p: dict[str, Any]) -> str:
    return (
        f"您候補的「{_str(p, 'course_name')}」（{_dt(p, 'session_start')} 開始）已有名額，"
        f"請於 {_dt(p, 'deadline')} 前完成繳費，逾期將取消並由下一位遞補。"
    )


def _promotion_expired(p: dict[str, Any]) -> str:
    return f"您遞補的「{_str(p, 'course_name')}」（{_dt(p, 'session_start')} 開始）因逾期未繳費，已取消。"


def _waitlist_cancelled(p: dict[str, Any]) -> str:
    return f"「{_str(p, 'course_name')}」（{_dt(p, 'session_start')} 開始）已截止候補，您未取得名額，候補已取消。"


def _session_cancelled(p: dict[str, Any]) -> str:
    return f"「{_str(p, 'course_name')}」{_dt(p, 'session_start')} 的場次已停課，您的報名已取消；已付款者將全額退款。"


def _reservation_venue_closed(p: dict[str, Any]) -> str:
    return (
        f"{_str(p, 'venue_name')}因{_choice(p, 'reason', _VENUE_REASONS)}，"
        f"您 {_dt(p, 'reservation_start')} 的預約已取消；已付款者將全額退款。"
    )


def _violation_recorded(p: dict[str, Any]) -> str:
    text = (
        f"您因{_choice(p, 'reason', _VIOLATION_REASONS)}（{_str(p, 'source_name')}，{_dt(p, 'occurred_at')}）"
        "被記違規 1 點"
    )
    total = p.get("total_points")
    if total is not None:
        if not isinstance(total, int) or isinstance(total, bool) or total < 0:
            raise ValueError("payload 欄位 total_points 須為非負整數")
        text += f"，目前累計 {total} 點"
    return text + "。"


def _suspension_started(p: dict[str, Any]) -> str:
    return (
        f"您的違規點數已達停權門檻，帳號自即日起停權至 {_date(p, 'end_date')}（含當天）。"
        "停權期間不能預約場地或報名課程，仍可刷卡入場與取消既有預約或報名。"
    )


# event_type 登錄表：只含 FR 1.9 的 7 種；新增事件須先改 FR 1.9 與 Story 2.9
EVENT_TYPES: dict[str, Callable[[dict[str, Any]], str]] = {
    "waitlist_promoted": _waitlist_promoted,
    "promotion_expired": _promotion_expired,
    "waitlist_cancelled": _waitlist_cancelled,
    "session_cancelled": _session_cancelled,
    "reservation_venue_closed": _reservation_venue_closed,
    "violation_recorded": _violation_recorded,
    "suspension_started": _suspension_started,
}


class NotificationService:
    def notify(self, uow: UnitOfWork, member_id: int, event_type: str, payload: dict[str, Any]) -> None:
        builder = EVENT_TYPES.get(event_type)
        if builder is None:
            raise ValueError("未登錄的通知事件類型")
        if not isinstance(payload, dict):
            raise ValueError("通知 payload 須為 dict")
        try:
            content = builder(payload)
        except KeyError as exc:
            raise ValueError(f"通知 payload 缺少欄位 {exc.args[0]}") from None
        repo.insert_notification(
            uow.session, member_id=member_id, event_type=event_type, content=content, created_at=uow.now
        )


def list_my_notifications(engine: Engine, clock: Clock, member_id: int) -> list[dict]:
    """會員查看自己的通知（以登入身分取得，不接受他人 id）。"""
    with open_uow(engine, clock) as uow:
        return repo.list_for_member(uow.session, member_id, LIST_LIMIT)


def has_notifications(uow: UnitOfWork, member_id: int) -> bool:
    """供 seed 判斷冪等用。"""
    return repo.count_for_member(uow.session, member_id) > 0
