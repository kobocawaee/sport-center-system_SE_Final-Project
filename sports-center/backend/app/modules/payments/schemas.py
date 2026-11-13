"""payments 的請求／回應型別。"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

INT64_MAX = 2**63 - 1  # 超過會讓資料庫整數溢位而回 500
SourceType = Literal["reservation", "member_ticket", "enrollment"]


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: SourceType
    target: int = Field(ge=1, le=INT64_MAX)
    outcome: Literal["success", "failure"]


class PaymentOut(BaseModel):
    result: Literal["paid", "failed"]
    payment_id: int | None
    amount: int
    item_name: str


class PaymentPreviewOut(BaseModel):
    source_type: SourceType
    item_name: str
    amount: int
