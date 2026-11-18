"""票種的請求／回應型別（Story 5.1）。自訂訊息不含使用者輸入值。"""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.platform.schemas import TaipeiDatetime

MemberCategory = Literal["general", "senior", "disabled", "local_resident"]

TicketKind = Literal["single", "punch_card", "monthly"]
TicketStatus = Literal["active", "inactive"]
USES_MAX = 999
VALID_DAYS_MAX = 3650
PRICE_MAX = 1_000_000  # 與 booking 的 PRICE_MAX 同上限（不跨模組 import schemas）


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


TicketName = Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")]
VenueId = Annotated[int, Field(strict=True, ge=1, le=2**63 - 1)]
Uses = Annotated[int, Field(strict=True, ge=1, le=USES_MAX)]
ValidDays = Annotated[int, Field(strict=True, ge=1, le=VALID_DAYS_MAX)]
Price = Annotated[int, Field(strict=True, ge=1, le=PRICE_MAX)]


def merged_problems(kind: str, uses: int | None) -> list[dict]:
    """跨欄位規則（只有計次卡有次數）；回傳 VALIDATION_ERROR 的 fields 項目，空串列＝通過。"""
    if kind == "punch_card" and uses is None:
        return [{"field": "uses", "reason": "計次卡須填寫次數"}]
    if kind != "punch_card" and uses is not None:
        return [{"field": "uses", "reason": "只有計次卡可填寫次數"}]
    return []


class TicketTypeCreate(BaseModel):
    name: TicketName
    venue_id: VenueId
    kind: TicketKind
    uses: Uses | None = None
    valid_days: ValidDays
    price: Price


class TicketTypeUpdate(BaseModel):
    """至少一欄；`uses` 允許 null（改為非計次卡時清除），其餘欄位不可為 null。"""

    model_config = ConfigDict(extra="forbid")

    name: TicketName | None = None
    venue_id: VenueId | None = None
    kind: TicketKind | None = None
    uses: Uses | None = None
    valid_days: ValidDays | None = None
    price: Price | None = None
    status: TicketStatus | None = None

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("須提供至少一個欄位")
        if any(getattr(self, f) is None for f in self.model_fields_set - {"uses"}):
            raise ValueError("欄位不可為 null")
        return self


class TicketTypeOut(BaseModel):
    id: int
    name: str
    venue_id: int
    venue_name: str
    kind: TicketKind
    uses: int | None
    valid_days: int
    price: int
    status: TicketStatus
    created_at: TaipeiDatetime


class CounterSaleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_no: Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=64)]
    ticket_type_id: VenueId  # 1～int64 上限，與 venue_id 同範圍


class TicketQuoteOut(BaseModel):
    """櫃台售票前的唯讀報價：金額與線上購買、售票同一套計算（MemberTicketSource.prepare）。"""

    member_no: str
    member_name: str
    member_category: MemberCategory
    ticket_type_id: int
    item_name: str
    amount: int


class CounterSaleOut(BaseModel):
    payment_id: int
    member_no: str
    member_name: str
    item_name: str
    amount: int


class EntryScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_no: Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=64)]


class EntryTicketOut(BaseModel):
    id: int
    kind: TicketKind
    remaining_uses: int | None  # 月票為 NULL（不限）
    end_date: date


class EntryScanOut(BaseModel):
    entry_id: int
    member_no: str
    member_name: str
    venue_id: int
    venue_name: str
    entry_at: TaipeiDatetime
    occupancy: int  # 入場後的在場人數
    capacity: int
    ticket: EntryTicketOut


class ExitScanOut(BaseModel):
    entry_id: int
    member_no: str
    member_name: str
    venue_id: int
    venue_name: str
    entry_at: TaipeiDatetime
    exit_at: TaipeiDatetime
    stay_minutes: int  # 停留分鐘數（≥0）
    billable_hours: int  # 計費時數（≥1）
    deducted: int  # 本次離場加扣的次數
    shortfall_hours: int  # 次數不足時還差幾小時（0 表示無差額；月票恆為 0）
    occupancy: int  # 離場後的在場人數
    capacity: int
    ticket: EntryTicketOut


class OccupancyOut(BaseModel):
    """公開的即時在場人數（Story 5.9）：每個開放中的入場制場地一筆。"""

    venue_id: int
    name: str
    current: int  # 未離場的入場筆數（即時現算）
    capacity: int


EffectiveStatus = Literal["active", "expired", "exhausted", "refunded"]


class MemberTicketOut(BaseModel):
    """會員票券（Story 5.10）。`effective_status` 於讀取時由 `member_ticket_effective(今天)` 判定，前端不推算。"""

    id: int
    ticket_name: str
    kind: TicketKind
    venue_id: int
    venue_name: str
    total_uses: int | None  # 月票為 NULL
    remaining_uses: int | None  # 月票為 NULL（前端顯示「不限」）
    start_date: date
    end_date: date
    effective_status: EffectiveStatus
    refundable: bool  # 後端判斷能不能退費（Story 6.3，與退費、試算同一個判斷）；前端只依它決定按鈕可否按


class MyEntryOut(BaseModel):
    id: int
    venue_id: int
    venue_name: str
    entry_at: TaipeiDatetime
    exit_at: TaipeiDatetime | None  # 尚未離場為 NULL
