"""價格規則與身分別折扣的請求／回應型別（Story 4.3）。自訂訊息不含使用者輸入值。"""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from app.platform.schemas import TaipeiDatetime

TimeType = Literal["weekday", "holiday"]
Category = Literal["general", "senior", "disabled", "local_resident"]
RuleState = Literal["current", "scheduled", "superseded"]
PRICE_MAX = 1_000_000
PriceInt = Annotated[int, Field(strict=True, gt=0, le=PRICE_MAX)]


class PriceRuleCreate(BaseModel):
    venue_id: Annotated[int, Field(ge=1, le=2**63 - 1)]
    time_type: TimeType
    price: PriceInt
    effective_date: date


class PriceRuleOut(BaseModel):
    id: int
    venue_id: int
    time_type: TimeType
    price: int
    effective_date: date
    created_at: TaipeiDatetime
    state: RuleState


class CategoryDiscountSet(BaseModel):
    category: Category
    rate: Decimal
    effective_date: date

    @field_validator("rate")
    @classmethod
    def _rate_range(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("折扣率不正確")
        if not (Decimal(0) < v <= Decimal(1)):
            raise ValueError("折扣率須大於 0 且不超過 1")
        if v != v.quantize(Decimal("0.01")):
            raise ValueError("折扣率最多兩位小數")
        return v.quantize(Decimal("0.01"))


class CategoryDiscountOut(BaseModel):
    id: int
    category: Category
    rate: Decimal
    effective_date: date
    state: RuleState


SlotStatus = Literal["available", "booked", "closed", "ended"]


class SlotOut(BaseModel):
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    status: SlotStatus
    amount: int | None  # 僅 available 有金額（本人身分別折後）


class SlotVenueOut(BaseModel):
    id: int
    name: str
    venue_type: str
    open_time: str  # HH:MM
    close_time: str  # HH:MM


class SlotsOut(BaseModel):
    use_date: date
    today: date  # 伺服器（Clock）的今天；日期選擇器的起點，避免依賴瀏覽器時鐘
    window_days: int  # 預約窗口天數（規則參數）；可選使用日為 today 至 today+window_days
    venue: SlotVenueOut
    slots: list[SlotOut]  # 全天 24 個整點格（00:00～23:00）
    booked_hours: int  # 該會員同使用日、同場地類型已預約小時（R10）
    cap_hours: int  # 每日上限（規則參數）
    server_now: TaipeiDatetime  # Clock.now()；前端據此估算確認步驟的繳費期限與剩餘時間
    payment_deadline_hours: int  # 繳費期限小時數（規則參數）；估算期限＝min(server_now＋此值, 使用開始時間)，以建立回應為準


class ReservationCreate(BaseModel):
    venue_id: Annotated[int, Field(ge=1, le=2**63 - 1)]
    start_at: datetime  # 無時區者視為台北時間
    hours: Annotated[int, Field(strict=True, ge=1, le=24)]


class ReservationVenueOut(BaseModel):
    id: int
    name: str


class ReservationOut(BaseModel):
    id: int
    status: str
    venue: ReservationVenueOut
    use_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    amount_payable: int
    payment_deadline: TaipeiDatetime | None
    server_now: TaipeiDatetime  # Clock.now()；前端據此算與瀏覽器的時差


class CheckinMemberOut(BaseModel):
    id: int
    member_no: str
    name: str


class CheckinCandidateOut(BaseModel):
    id: int
    venue: ReservationVenueOut
    use_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    window_start: TaipeiDatetime
    window_end: TaipeiDatetime
    in_window: bool  # 僅供畫面提示；點交端點才是最終裁決


class CheckinCandidatesOut(BaseModel):
    member: CheckinMemberOut
    server_now: TaipeiDatetime
    candidates: list[CheckinCandidateOut]


class CheckinOut(BaseModel):
    id: int
    status: str
    venue: ReservationVenueOut
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime


ReservationStatus = Literal["pending_payment", "confirmed", "in_use", "completed", "cancelled", "no_show"]


class MyReservationOut(BaseModel):
    id: int
    status: ReservationStatus
    venue: ReservationVenueOut
    use_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    amount_payable: int
    cancel_reason: str | None
    payment_deadline: TaipeiDatetime | None  # 僅待繳費
    server_now: TaipeiDatetime | None  # 僅待繳費：Clock.now()，前端據此算剩餘時間
    checkin_window_minutes: int | None  # 僅已確認：點交時間窗（規則參數），供點交白話說明
    cancellable: bool  # 後端判斷（待繳費／已確認且尚未開始），前端只依它決定「取消預約」鈕可否按（Story 6.2）


class CancelReservationOut(BaseModel):
    id: int
    status: Literal["cancelled"]
    cancel_reason: Literal["member_cancelled", "staff_cancelled"]
    refund_amount: int  # 退款金額；無退款為 0


class CounterReservationOut(BaseModel):
    """櫃台會員卡片展開的預約清單（Story 6.2）：未來與進行中。"""

    id: int
    status: ReservationStatus
    venue: ReservationVenueOut
    use_date: date
    start_at: TaipeiDatetime
    end_at: TaipeiDatetime
    amount_payable: int
    cancellable: bool
