"""compliance 的請求／回應型別。"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.platform.schemas import TaipeiDatetime


class ViolationOut(BaseModel):
    id: int
    source_type: Literal["reservation", "enrollment"]
    source_id: int
    reason: Literal["no_show", "absent"]
    occurred_at: TaipeiDatetime
    revoked: bool
    revoke_reason: str | None
    revoked_at: TaipeiDatetime | None
    revoked_by_name: str | None = Field(None, description="撤銷的員工姓名；會員查詢時一律為 null")


class MemberBriefOut(BaseModel):
    id: int
    member_no: str
    name: str


class SuspensionSummaryOut(BaseModel):
    violation_points: int = Field(description="目前點數（停權開始後重新計算、不含已撤銷）")
    suspension_end_date: date | None = Field(description="停權結束日（含當天）；無停權、已取消或已期滿為 null")


class ViolationListOut(BaseModel):
    member: MemberBriefOut
    items: list[ViolationOut]


class RevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 不得含 NUL（\x00）：PostgreSQL 的文字欄位不收，會變成 500（與 access/schemas.py 的 TicketName 同一做法）
    reason: str = Field(max_length=500, pattern=r"^[^\x00]*$", description="撤銷原因；空白或全空白回 422 REASON_REQUIRED")
