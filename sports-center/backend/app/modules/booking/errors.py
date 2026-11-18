"""booking 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "NO_PRICE_RULE": ErrorSpec(422, "此場地尚未設定價格"),
        "PRICE_RULE_EXISTS": ErrorSpec(409, "同場地、同時段類型、同生效日已有價格規則"),
        "OUT_OF_WINDOW": ErrorSpec(422, "使用日不在可預約的範圍內"),
        "RESERVATION_OVERLAP": ErrorSpec(409, "該時段已被預約"),
        "VENUE_CLOSED": ErrorSpec(422, "此場地目前無法預約"),
        "VENUE_NOT_RESERVABLE": ErrorSpec(422, "此場地不開放預約"),
        "INVALID_SLOT": ErrorSpec(422, "預約時段必須是整點開始的連續時段"),
        "OUTSIDE_OPENING_HOURS": ErrorSpec(422, "預約時段超出場地開放時間"),
        "SLOT_IN_PAST": ErrorSpec(422, "預約時段已經開始，請改選之後的時段"),
        "DAILY_CAP_EXCEEDED": ErrorSpec(422, "已超過每日預約上限"),
        "VENUE_HAS_FUTURE_RESERVATIONS": ErrorSpec(409, "此場地仍有未來的預約，無法改為維修中或停用"),
        "PAYMENT_DEADLINE_PASSED": ErrorSpec(422, "已超過繳費期限，無法付款"),
        "RESERVATION_NOT_PAYABLE": ErrorSpec(422, "此預約目前無法付款"),
        "NO_CHECKIN_CANDIDATE": ErrorSpec(404, "查無可點交的場地預約"),
        "CHECKIN_WINDOW_CLOSED": ErrorSpec(422, "不在可點交時間內"),
        "RESERVATION_NOT_CONFIRMED": ErrorSpec(422, "這筆預約不是「已確認」狀態，無法點交"),
        "CANCEL_AFTER_START": ErrorSpec(422, "預約已開始，無法取消"),
        "RESERVATION_NOT_CANCELLABLE": ErrorSpec(422, "這筆預約目前無法取消"),
        "PAST_EFFECTIVE_DATE": ErrorSpec(422, "生效日不可早於今天"),
    }
)
