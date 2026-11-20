"""可調規則參數的允許範圍（單一來源）。GET 回傳給前端顯示，PUT 依此檢查。

比例 `punch_card_fee_rate` 為 0～1（含）；其餘皆為整數，下限 1，上限依人工決定（Story 9.2 決定 A）。
上限是避免日期／時間溢位或 DB int4 溢位造成 500（見 spec 的上限表）。
"""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Range:
    min: Decimal
    max: Decimal
    integer: bool


def _int(upper: int) -> Range:
    return Range(Decimal(1), Decimal(upper), True)


RANGES: dict[str, Range] = {
    "reservation_window_days": _int(365),
    "reservation_daily_cap_hours": _int(24),
    "payment_deadline_hours": _int(720),
    "checkin_window_minutes": _int(1440),
    "punch_card_fee_rate": Range(Decimal(0), Decimal(1), False),
    "suspension_threshold": _int(1000),
    "suspension_days": _int(3650),
    "reservation_cancel_refund_days_before": _int(365),
    "session_cancel_refund_hours_before": _int(720),
    "waitlist_cutoff_hours": _int(720),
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
    text = format(value.normalize(), "f")
    return text
