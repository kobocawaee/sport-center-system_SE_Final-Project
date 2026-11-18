"""場地預約的純函式規則（Story 4.5）：無 I/O、不取時間，時間一律由呼叫端傳入。"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.platform.errors import DomainError

_TAIPEI = ZoneInfo("Asia/Taipei")  # 刻意不 import clock：本模組不得依賴時間來源


def payment_deadline(created_at: datetime, start_at: datetime, deadline_hours: int = 24) -> datetime:
    """繳費期限（R16）：建立後 `deadline_hours` 小時，但不晚於使用開始時間。"""
    return min(created_at + timedelta(hours=deadline_hours), start_at)


def to_taipei(start_at: datetime) -> datetime:
    """請求時間換算為台北時間；沒帶時區者視為台北時間。"""
    return start_at.replace(tzinfo=_TAIPEI) if start_at.tzinfo is None else start_at.astimezone(_TAIPEI)


def check_slot_format(
    start: datetime, hours: int, open_time: time, close_time: time
) -> tuple[datetime, date]:
    """清單 ② 整點、同日且在營業時間內（INVALID_SLOT／OUTSIDE_OPENING_HOURS），回傳 (結束時間, 使用日)。

    `start` 須為 aware 的台北時間（見 `to_taipei`）。"""
    if start.minute or start.second or start.microsecond:
        raise DomainError("INVALID_SLOT")
    end = start + timedelta(hours=hours)
    use_date = start.date()
    open_at = datetime.combine(use_date, open_time, tzinfo=_TAIPEI)
    close_at = datetime.combine(use_date, close_time, tzinfo=_TAIPEI)
    if start < open_at or end > close_at:
        raise DomainError(
            "OUTSIDE_OPENING_HOURS",
            {"open_time": open_time.strftime("%H:%M"), "close_time": close_time.strftime("%H:%M")},
        )
    return end, use_date


def check_slot_timing(start: datetime, use_date: date, today: date, window_days: int, now: datetime) -> None:
    """清單 ④ R9 預約窗口（OUT_OF_WINDOW）、⑤ 時段尚未開始（SLOT_IN_PAST，開始時間 ≤ 現在即失敗）。"""
    if not (today <= use_date <= today + timedelta(days=window_days)):
        raise DomainError("OUT_OF_WINDOW", {"today": today.isoformat(), "window_days": window_days})
    if start <= now:
        raise DomainError("SLOT_IN_PAST")


def check_slot_rules(
    start: datetime, hours: int, open_time: time, close_time: time, today: date, window_days: int, now: datetime
) -> tuple[datetime, date]:
    """清單 ②④⑤ 依序檢查（第一個失敗者決定錯誤），回傳 (結束時間, 使用日)。

    建立預約在 ② 與 ④ 之間要插入 ③ 停權檢查，故 booking 分兩段呼叫；本函式是兩段的組合。"""
    end, use_date = check_slot_format(start, hours, open_time, close_time)
    check_slot_timing(start, use_date, today, window_days, now)
    return end, use_date


def check_daily_cap(use_date: date, venue_type: str, booked_hours: int, requested_hours: int, cap_hours: int) -> None:
    """清單 ⑦ R10 每日上限：同會員、同使用日、同場地類型已占時數＋本次時數不得超過上限（等於上限可）。

    `booked_hours` 為 pending_payment（未逾期）＋confirmed＋in_use＋completed 的合計，由呼叫端統計。
    """
    if booked_hours + requested_hours > cap_hours:
        raise DomainError(
            "DAILY_CAP_EXCEEDED",
            {
                "use_date": use_date.isoformat(),
                "venue_type": venue_type,
                "booked_hours": booked_hours,
                "requested_hours": requested_hours,
                "cap_hours": cap_hours,
            },
        )


def checkin_window(start_at: datetime, minutes: int) -> tuple[datetime, datetime]:
    """可點交時間窗（FR 2.6）：以整筆預約的開始時間為準，開始前後各 `minutes` 分鐘，兩端都算。"""
    delta = timedelta(minutes=minutes)
    return start_at - delta, start_at + delta


def check_checkin_window(start_at: datetime, now: datetime, minutes: int) -> None:
    """不在時間窗內拋 `CHECKIN_WINDOW_CLOSED`；details 帶台北時間 ISO 字串與 reason（too_early｜too_late）。"""
    ws, we = checkin_window(start_at, minutes)
    if ws <= now <= we:
        return
    raise DomainError(
        "CHECKIN_WINDOW_CLOSED",
        {
            "window_start": ws.astimezone(_TAIPEI).isoformat(),
            "window_end": we.astimezone(_TAIPEI).isoformat(),
            "reason": "too_early" if now < ws else "too_late",
        },
    )


def check_cancellable(status: str, start_at: datetime, now: datetime, payment_deadline: datetime | None) -> None:
    """取消預約的資格（Story 6.2，取消、退款試算與兩個清單的 `cancellable` 共用）。

    順序：狀態不是待繳費／已確認 → `RESERVATION_NOT_CANCELLABLE`；now ≥ 開始時間 → `CANCEL_AFTER_START`；
    待繳費且已過繳費期限（now ≥ `payment_deadline`，與付款的逾期判斷一致）但排程尚未取消 → `RESERVATION_NOT_CANCELLABLE`，
    由排程以 `payment_timeout` 取消，不讓會員手動取消而把原因記成 `member_cancelled`。
    """
    if status not in ("pending_payment", "confirmed"):
        raise DomainError("RESERVATION_NOT_CANCELLABLE", {"reservation_status": status})
    if now >= start_at:
        raise DomainError("CANCEL_AFTER_START")
    if status == "pending_payment" and (payment_deadline is None or now >= payment_deadline):
        raise DomainError("RESERVATION_NOT_CANCELLABLE", {"reservation_status": status})


def is_cancellable(status: str, start_at: datetime, now: datetime, payment_deadline: datetime | None) -> bool:
    """`check_cancellable` 的布林版，供清單的 `cancellable` 欄位使用（前端只依它決定按鈕可否按）。"""
    try:
        check_cancellable(status, start_at, now, payment_deadline)
    except DomainError:
        return False
    return True


def is_checkin_expired(start_at: datetime, now: datetime, minutes: int) -> bool:
    """點交時間已過（Story 7.1 未到場判定）：`now` 晚於 `checkin_window` 的截止時間；截止那一秒仍可點交（與 `check_checkin_window` 一致）。"""
    return now > checkin_window(start_at, minutes)[1]
