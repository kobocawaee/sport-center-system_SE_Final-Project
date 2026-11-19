"""課程的請求／回應型別（Story 8.1）。自訂訊息不含使用者輸入值。"""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from app.platform.schemas import TaipeiDatetime

CourseStatus = Literal["active", "inactive"]
SEAT_LIMIT_MAX = 9999
PRICE_MAX = 1_000_000  # 與 booking、access 的 PRICE_MAX 同上限（不跨模組 import schemas）


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


CourseName = Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")]
Description = Annotated[str, BeforeValidator(_strip), Field(max_length=500, pattern=r"^[^\x00]*$")]
def _blank_to_none(value: str | None) -> str | None:
    """說明去空白後為空字串時視為未填（None），讓 API 只有一種「無說明」。"""
    return value or None


RefId = Annotated[int, Field(strict=True, ge=1, le=2**63 - 1)]
SeatLimit = Annotated[int, Field(strict=True, ge=1, le=SEAT_LIMIT_MAX)]
Price = Annotated[int, Field(strict=True, ge=1, le=PRICE_MAX)]


class CourseCreate(BaseModel):
    name: CourseName
    coach_id: RefId
    classroom_id: RefId
    seat_limit: SeatLimit
    price: Price
    description: Description | None = None

    _description_blank = field_validator("description")(_blank_to_none)


class CourseUpdate(BaseModel):
    """至少一欄；`description` 允許 null（清除說明），其餘欄位不可為 null。"""

    model_config = ConfigDict(extra="forbid")

    name: CourseName | None = None
    coach_id: RefId | None = None
    classroom_id: RefId | None = None
    seat_limit: SeatLimit | None = None
    price: Price | None = None
    description: Description | None = None
    status: CourseStatus | None = None

    _description_blank = field_validator("description")(_blank_to_none)

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("須提供至少一個欄位")
        if any(getattr(self, f) is None for f in self.model_fields_set - {"description"}):
            raise ValueError("欄位不可為 null")
        return self


class CourseOut(BaseModel):
    id: int
    name: str
    coach_id: int
    coach_name: str
    classroom_id: int
    classroom_name: str
    seat_limit: int
    price: int
    description: str | None
    status: CourseStatus
    created_at: TaipeiDatetime


SessionStatus = Literal["open", "cancelled"]
SessionFilter = Literal["open", "cancelled", "ended"]


class SessionCreate(BaseModel):
    """排定場次。時間沒帶時區視為台北時間；結束須晚於開始。"""

    model_config = ConfigDict(extra="forbid")

    start_at: datetime
    end_at: datetime

    @field_validator("end_at")
    @classmethod
    def _end_after_start(cls, value: datetime, info: ValidationInfo) -> datetime:
        start = info.data.get("start_at")
        if start is not None and (value.tzinfo is None) == (start.tzinfo is None) and value <= start:
            raise ValueError("結束時間須晚於開始時間")
        return value


class SessionOut(BaseModel):
    id: int
    course_id: int
    course_name: str
    coach_id: int
    coach_name: str
    classroom_id: int
    classroom_name: str
    session_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    status: SessionStatus
    # 管理分支（manage_course）才有：報名、候補、待繳費人數與已報名者已付金額加總（停課可退總額）
    enrolled_count: int | None = None
    waitlist_count: int | None = None
    pending_count: int | None = None
    refundable_total: int | None = None
    # 會員分支才有：剩餘名額與依身分別算的實付金額
    remaining_seats: int | None = None
    amount_payable: int | None = None
    # 會員分支才有：額滿且距開始超過截止小時才可候補（後端算）、本人候補順位（非候補中為 null）、截止小時數（對話文案用）
    waitlist_open: bool | None = None
    my_waitlist_position: int | None = None
    # 本人在該場次報過名且未取消（enrolled／waitlisted／pending_payment／attended／absent）；前端據此不顯示候補區（Story 8.4 審查）
    already_enrolled: bool | None = None
    waitlist_cutoff_hours: int | None = None
    # 本人在該場次的有效報名狀態（無則 null）；課程場次頁依此顯示徽章（Story 8.9 審查）
    my_enrollment_status: Literal["enrolled", "waitlisted", "pending_payment", "attended", "absent"] | None = None


EnrollmentStatus = Literal["enrolled", "waitlisted", "pending_payment", "attended", "absent", "cancelled"]


class MyEnrollmentSession(BaseModel):
    id: int
    course_name: str
    classroom_name: str
    coach_name: str
    session_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    status: SessionStatus


class MyEnrollmentOut(BaseModel):
    """會員本人的報名紀錄（Story 8.9）。不適用的欄位恆存在、值為 null。"""

    id: int
    status: EnrollmentStatus
    amount_payable: int | None
    session: MyEnrollmentSession
    waitlist_position: int | None  # 僅 waitlisted，即時計算
    payment_deadline: TaipeiDatetime | None  # 僅 pending_payment
    server_now: TaipeiDatetime | None  # 僅 pending_payment
    refundable_amount: int | None  # 僅 enrolled：現在取消可退金額
    cancellable: bool


class CancelEnrollmentOut(BaseModel):
    id: int
    status: Literal["cancelled"]
    refund_amount: int


class WaitlistOut(BaseModel):
    enrollment_id: int
    session_id: int
    status: Literal["waitlisted"]
    position: int


class CoachSessionOut(BaseModel):
    id: int
    course_id: int
    course_name: str
    classroom_id: int
    classroom_name: str
    session_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    status: SessionStatus
    enrolled_count: int
    seat_limit: int
    waitlist_count: int


class RosterRowOut(BaseModel):
    enrollment_id: int
    member_no: str
    name: str
    status: Literal["enrolled", "attended", "absent"]


class RollCallMark(BaseModel):
    enrollment_id: int = Field(ge=1, le=2**63 - 1)
    result: Literal["attended", "absent"]


class RollCallIn(BaseModel):
    marks: list[RollCallMark] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def _no_duplicates(self):
        ids = [m.enrollment_id for m in self.marks]
        if len(ids) != len(set(ids)):
            raise ValueError("同一筆報名不可重複點名")
        return self


class RollCallOut(BaseModel):
    session_id: int
    revoked_enrollment_ids: list[int]


class RosterOut(BaseModel):
    session_id: int
    course_name: str
    classroom_name: str
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    status: SessionStatus
    enrolled_count: int
    seat_limit: int
    waitlist_count: int
    roll_call_open: bool
    members: list[RosterRowOut]
