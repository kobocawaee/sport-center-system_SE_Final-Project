"""courses 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "INVALID_COACH": ErrorSpec(422, "教練須為啟用中教練"),
        "COURSE_VENUE_NOT_CLASSROOM": ErrorSpec(422, "教室須為課程制場地"),
        "SEAT_LIMIT_EXCEEDS_CAPACITY": ErrorSpec(422, "名額不可超過教室容量"),
        "COURSE_SCHEDULE_CONFLICT": ErrorSpec(409, "場次時間衝突"),
        "SESSION_ALREADY_CANCELLED": ErrorSpec(409, "這個場次已停課"),
        "SESSION_FULL": ErrorSpec(409, "這個場次已額滿"),
        "ALREADY_ENROLLED": ErrorSpec(409, "已報名或候補這個場次"),
        "SESSION_ENROLLMENT_CHANGED": ErrorSpec(409, "報名狀況剛有變動，請重新確認後再停課"),
        "COURSE_INACTIVE": ErrorSpec(422, "這個課程目前無法報名"),
        "SESSION_NOT_OPEN": ErrorSpec(422, "這個場次目前無法報名"),
        "SESSION_STARTED": ErrorSpec(422, "這個場次已開始"),
        "SESSION_NOT_FULL": ErrorSpec(422, "這個場次還有名額"),
        "ENROLLMENT_NOT_CANCELLABLE": ErrorSpec(422, "這筆報名目前無法取消"),
        "ENROLLMENT_NOT_PAYABLE": ErrorSpec(422, "這筆報名目前無法付款"),
        "ROLL_CALL_NOT_OPEN": ErrorSpec(422, "開始前 30 分鐘才開放點名"),
        "ROLL_CALL_CLOSED": ErrorSpec(422, "這個場次的點名已截止"),
        "ENROLLMENT_NOT_ROLLCALLABLE": ErrorSpec(422, "這筆報名目前無法點名"),
        "WAITLIST_CLOSED": ErrorSpec(422, "已額滿且不開放候補"),
    }
)
