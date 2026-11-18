"""退費試算的純函式（Story 6.2）：無 I/O、不取時間；時間與規則參數一律由呼叫端傳入。"""
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from app.domain.ticket_status import ACTIVE
from app.platform.errors import DomainError

_TAIPEI = ZoneInfo("Asia/Taipei")  # 刻意不 import clock：本模組不得依賴時間來源


def reservation_refund_deadline(use_date: date, days_before: int) -> datetime:
    """全額退費的截止時間（不含）：使用日往前 `days_before − 1` 天的台北 00:00。

    例：`days_before=1` → 使用日 00:00（前一天 23:59:59 仍全額）；`days_before=2` → 使用日前一天 00:00。
    """
    return datetime.combine(use_date - timedelta(days=days_before - 1), time(0), tzinfo=_TAIPEI)


def reservation_refund(amount: int, use_date: date, now: datetime, days_before: int) -> int:
    """場地預約取消的可退金額（R6）：早於 `reservation_refund_deadline` 取消全額退，否則 0。

    `days_before` 取自規則參數 `reservation_cancel_refund_days_before`（由呼叫端讀出傳入）。
    `now` 須為 aware 時間；以台北時區比較。
    """
    return amount if now.astimezone(_TAIPEI) < reservation_refund_deadline(use_date, days_before) else 0


def session_refund(amount: int, start_at: datetime, now: datetime, hours_before: int) -> int:
    """課程報名取消的可退金額（R6，Story 8.5）：距開始 >= `hours_before` 小時（含剛好）全額退，否則 0。

    `hours_before` 取自規則參數 `session_cancel_refund_hours_before`，由呼叫端讀出傳入；`now`、`start_at` 須為 aware 時間。
    """
    return amount if start_at - now >= timedelta(hours=hours_before) else 0


# ---- 會員票券退費（Story 6.3）----

_ONE = Decimal(1)


def punch_card_refund(paid: int, remaining: int, total: int, fee_rate: Decimal) -> int:
    """計次卡退費（R3）：付款 × 剩餘 ÷ 總次數 ×（1 − 手續費比例），四捨五入到整數元（ROUND_HALF_UP），不超過付款。

    一律用 Decimal：不用浮點數，也不用內建 `round()`（銀行家捨入，2.5 會變 2）。
    `fee_rate` 取自規則參數 `punch_card_fee_rate`，由呼叫端讀出傳入；分子先乘完再除以 `total`，剛好 .5 時不會因中間捨入而偏差。
    """
    if total <= 0 or not 0 <= remaining <= total or not Decimal(0) <= fee_rate <= _ONE or paid < 0:
        raise ValueError("退費參數不合理")
    value = Decimal(paid) * remaining * (_ONE - fee_rate) / total
    return min(int(value.quantize(_ONE, rounding=ROUND_HALF_UP)), paid)


def single_or_monthly_refund(paid: int, ever_entered: bool) -> int:
    """單次票與月票（R13）：未曾入場全額退；曾入場拋 `TICKET_USED_NOT_REFUNDABLE`。"""
    if ever_entered:
        raise DomainError("TICKET_USED_NOT_REFUNDABLE")
    return paid


def check_refundable(effective_status: str, kind: str, in_field: bool, ever_entered: bool) -> None:
    """票券能不能退的唯一判斷（退費、試算與兩個票券清單的 `refundable` 共用）。

    `effective_status` 由呼叫端取自 `member_ticket_effective`／`effective_status`（AD-8），本函式不另寫過期、用完的條件。
    順序：① 不是有效 → `TICKET_NOT_REFUNDABLE`；② 月票曾入場（含在場中）→ `TICKET_USED_NOT_REFUNDABLE`；
    ③ 在場中 → `TICKET_NOT_REFUNDABLE`（離場還會依停留時間加扣次數，退費依當下剩餘次數會多退）。
    """
    if effective_status != ACTIVE:
        raise DomainError("TICKET_NOT_REFUNDABLE", {"effective_status": effective_status})
    if kind == "monthly" and ever_entered:
        raise DomainError("TICKET_USED_NOT_REFUNDABLE")
    if in_field:
        raise DomainError("TICKET_NOT_REFUNDABLE", {"reason": "in_field"})


def is_refundable(effective_status: str, kind: str, in_field: bool, ever_entered: bool) -> bool:
    try:
        check_refundable(effective_status, kind, in_field, ever_entered)
    except DomainError:
        return False
    return True
