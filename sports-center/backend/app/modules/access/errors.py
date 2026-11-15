"""access 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "TICKET_VENUE_NOT_ENTRY": ErrorSpec(422, "票種只能適用於入場制場地"),
    }
)
