"""courses 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "INVALID_COACH": ErrorSpec(422, "教練須為啟用中教練"),
        "COURSE_VENUE_NOT_CLASSROOM": ErrorSpec(422, "教室須為課程制場地"),
        "SEAT_LIMIT_EXCEEDS_CAPACITY": ErrorSpec(422, "名額不可超過教室容量"),
        "COURSE_SCHEDULE_CONFLICT": ErrorSpec(409, "場次時間衝突"),
        "SESSION_ALREADY_CANCELLED": ErrorSpec(409, "這個場次已停課"),
    }
)
