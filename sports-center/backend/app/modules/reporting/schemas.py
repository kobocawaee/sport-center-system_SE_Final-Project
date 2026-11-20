"""營運儀表板的輸出型別（Story 9.1）。"""
from datetime import date

from pydantic import BaseModel


class PeriodOut(BaseModel):
    date_from: date  # 起日（台北日期，含）
    date_to: date  # 迄日（台北日期，含）
    days: int


class OccupancyVenueOut(BaseModel):
    """即時在場人數（與 `GET /venues/occupancy` 同源）。"""

    venue_id: int
    name: str
    current: int
    capacity: int


class ReservationVenueUtilization(BaseModel):
    venue_id: int
    name: str
    open_hours_per_day: float
    open_hours: float  # 每日開放時數 × 期間天數
    reserved_hours: float
    reservation_count: int
    rate: float | None  # reserved_hours ÷ open_hours；開放時數為 0 時為 None


class EntryVenueUtilization(BaseModel):
    venue_id: int
    name: str
    capacity: int
    visits: int  # 期間入場人次
    peak_occupancy: int  # 期間尖峰在場人數
    peak_rate: float  # peak_occupancy ÷ capacity


class UtilizationOut(BaseModel):
    period: PeriodOut
    reservation_venues: list[ReservationVenueUtilization]
    entry_venues: list[EntryVenueUtilization]


class CourseFill(BaseModel):
    course_id: int
    name: str
    session_count: int
    seat_total: int
    filled: int
    rate: float | None  # 名額合計為 0 時為 None


class FillRateOut(BaseModel):
    period: PeriodOut
    courses: list[CourseFill]
    session_count: int
    seat_total: int
    filled: int
    rate: float | None


class RevenueRow(BaseModel):
    source_type: str  # reservation／member_ticket／enrollment
    payments: int
    refunds: int
    net: int  # payments − refunds


class RevenueOut(BaseModel):
    period: PeriodOut
    rows: list[RevenueRow]
    total: int
