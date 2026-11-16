"""access 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "TICKET_VENUE_NOT_ENTRY": ErrorSpec(422, "票種只能適用於入場制場地"),
        "TICKET_TYPE_UNAVAILABLE": ErrorSpec(422, "此票券已下架，無法購買"),
        "TICKET_VENUE_UNAVAILABLE": ErrorSpec(422, "此場地目前不開放，無法購買票券"),
        "ALREADY_INSIDE": ErrorSpec(409, "會員已在場內"),
        "VENUE_FULL": ErrorSpec(409, "人數已滿"),
        "NO_VALID_TICKET": ErrorSpec(422, "會員沒有可用的票券"),
        "TICKET_EXPIRED": ErrorSpec(422, "會員的票券已過期"),
        "TICKET_EXHAUSTED": ErrorSpec(422, "會員的票券次數已用完"),
        "NO_ENTRY_RECORD": ErrorSpec(404, "查無在場紀錄"),
        "TICKET_NOT_REFUNDABLE": ErrorSpec(422, "這張票券目前無法退費"),
        "TICKET_USED_NOT_REFUNDABLE": ErrorSpec(422, "已使用的月票不可退費"),
    }
)
