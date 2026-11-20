"""可調規則參數的允許範圍（單一來源）。GET 回傳給前端顯示，PUT 依此檢查。

比例 `punch_card_fee_rate` 為 0～1（含）；其餘皆為整數，下限 1，上限依人工決定（Story 9.2 決定 A）。
上限是避免日期／時間溢位或 DB int4 溢位造成 500（見 spec 的上限表）。
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

# 生效方式：new_only＝只影響之後建立的交易；immediate＝執行當下才讀，既有預約／報名也適用（Story 9.2 審查決定 D1）
Effect = Literal["new_only", "immediate"]


@dataclass(frozen=True)
class Range:
    min: Decimal
    max: Decimal
    integer: bool
    effect: Effect


def _int(upper: int, effect: Effect) -> Range:
    return Range(Decimal(1), Decimal(upper), True, effect)


RANGES: dict[str, Range] = {
    "reservation_window_days": _int(365, "new_only"),
    "reservation_daily_cap_hours": _int(24, "new_only"),
    "payment_deadline_hours": _int(720, "new_only"),
    "checkin_window_minutes": _int(1440, "immediate"),
    "punch_card_fee_rate": Range(Decimal(0), Decimal(1), False, "immediate"),
    "suspension_threshold": _int(1000, "immediate"),
    "suspension_days": _int(3650, "immediate"),
    "reservation_cancel_refund_days_before": _int(365, "immediate"),
    "session_cancel_refund_hours_before": _int(720, "immediate"),
    "waitlist_cutoff_hours": _int(720, "immediate"),
}


def normalize(key: str, value: Decimal) -> str | None:
    """範圍內回正規化字串（Decimal 去尾端 0、整數不帶小數點），超出範圍回 None。"""
    r = RANGES[key]
    if not value.is_finite() or value < r.min or value > r.max:
        return None
    if r.integer:
        if value != value.to_integral_value():
            return None
        return str(int(value))
    if value.is_zero():
        return "0"  # -0.0 也存 "0"，不留 "-0"
    return format(value.normalize(), "f")
