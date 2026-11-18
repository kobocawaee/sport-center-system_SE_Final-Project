"""場地的請求／回應型別（Story 4.1）。時間輸入與輸出一律 `HH:MM`；自訂訊息不含使用者輸入值。"""
import re
import unicodedata
from datetime import time
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, model_validator

from app.platform.schemas import TaipeiDatetime

UsageMode = Literal["reservation", "entry", "course"]
VenueStatus = Literal["open", "maintenance", "disabled"]
CAPACITY_MAX = 100_000
_HHMM = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


def normalize_venue_type(raw: str) -> str:
    """NFKC 全形半形正規化＋去頭尾空白：「羽球場 」與全形「羽球場」視為同一類型。"""
    return unicodedata.normalize("NFKC", raw).strip()


def _venue_type(value: object) -> object:
    return normalize_venue_type(value) if isinstance(value, str) else value


def _name(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def _parse_hhmm(value: object) -> object:
    if isinstance(value, str):
        if not _HHMM.match(value):
            raise ValueError("時間格式須為 HH:MM")
        return time(int(value[:2]), int(value[3:]))
    if isinstance(value, time):
        return value
    raise ValueError("時間格式須為 HH:MM")


# 輸入須為 "HH:MM" 字串；輸出 "HH:MM"
HHMM = Annotated[
    time,
    BeforeValidator(_parse_hhmm),
    PlainSerializer(lambda v: v.strftime("%H:%M"), return_type=str),
]
VenueName = Annotated[str, BeforeValidator(_name), Field(min_length=1, max_length=50, pattern=r"^[^\x00]+$")]
VenueType = Annotated[str, BeforeValidator(_venue_type), Field(min_length=1, max_length=30, pattern=r"^[^\x00]+$")]
Capacity = Annotated[int, Field(gt=0, le=CAPACITY_MAX)]


class VenueCreate(BaseModel):
    name: VenueName
    venue_type: VenueType
    usage_mode: UsageMode
    capacity: Capacity
    open_time: HHMM
    close_time: HHMM
    status: VenueStatus = "open"

    @model_validator(mode="after")
    def _hours(self):
        if self.open_time >= self.close_time:
            raise ValueError("開始時間須早於結束時間")
        return self


META_FIELDS = {"confirm", "seen_reservations"}


class SeenReservation(BaseModel):
    """管理員在確認對話看到的一筆受影響預約（id＋狀態）；後端重讀後逐筆比對。"""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[int, Field(ge=1, le=2**63 - 1)]
    status: Literal["pending_payment", "confirmed"]


class VenueUpdate(BaseModel):
    """至少一欄、不可為 null；open／close 的先後在 Service 以合併後的值檢查。"""

    model_config = ConfigDict(extra="forbid")

    name: VenueName | None = None
    venue_type: VenueType | None = None
    usage_mode: UsageMode | None = None
    capacity: Capacity | None = None
    open_time: HHMM | None = None
    close_time: HHMM | None = None
    status: VenueStatus | None = None
    # 改為維修中／停用時的確認（Story 6.4）：不是場地欄位，不寫入 venue，也不算「至少一欄」
    confirm: bool = False
    seen_reservations: Annotated[list[SeenReservation], Field(max_length=1000)] | None = None

    @model_validator(mode="after")
    def _not_empty(self):
        fields = self.model_fields_set - META_FIELDS
        if not fields:
            raise ValueError("須提供至少一個欄位")
        if any(getattr(self, f) is None for f in fields):
            raise ValueError("欄位不可為 null")
        if "seen_reservations" in self.model_fields_set and self.seen_reservations is None:
            raise ValueError("欄位不可為 null")
        return self


class VenueOut(BaseModel):
    id: int
    name: str
    venue_type: str
    usage_mode: UsageMode
    capacity: int
    open_time: HHMM
    close_time: HHMM
    status: VenueStatus
    created_at: TaipeiDatetime
