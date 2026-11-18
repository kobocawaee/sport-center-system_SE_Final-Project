"""payments 的請求／回應型別。"""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.platform.schemas import TaipeiDatetime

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


class PaymentItemOut(BaseModel):
    id: int
    created_at: TaipeiDatetime
    member_no: str
    member_name: str
    source_type: SourceType
    source_id: int
    type: Literal["payment", "refund"]
    method: Literal["online_sim", "counter"]
    amount: int
    staff_name: str | None  # 無經手員工（線上付款）為 null


class PaymentListOut(BaseModel):
    items: list[PaymentItemOut]
    total: int
    limit: int
    offset: int


class RefundPreviewOut(BaseModel):
    """退款試算（唯讀，Story 6.2、6.3）。

    `basis`：full＝全額、after_deadline＝超過期限不退、unpaid＝尚未付款（以上預約）、punch_card＝計次卡依剩餘次數扣手續費。
    `remaining_uses`／`total_uses`／`fee_rate` 只有計次卡有值，供前端顯示計算方式（金額一律後端值）。
    """

    source_type: Literal["reservation", "member_ticket"]
    item_name: str
    paid_amount: int
    refundable_amount: int
    basis: Literal["full", "after_deadline", "unpaid", "punch_card"]
    refund_deadline: TaipeiDatetime | None  # 全額退費的截止時間（預約）；尚未付款與票券為 null
    remaining_uses: int | None = None
    total_uses: int | None = None
    fee_rate: Decimal | None = None  # 手續費比例（0～1，字串）


class RefundRequest(BaseModel):
    """申請退費（Story 6.3）：`source_type` 只接受 member_ticket；預約退款一律走取消預約。"""

    model_config = ConfigDict(extra="forbid")

    source_type: Literal["member_ticket"]
    target: int = Field(ge=1, le=INT64_MAX)


class RefundOut(BaseModel):
    source_type: Literal["member_ticket"]
    target: int
    refund_id: int | None  # 可退金額為 0 時不寫退款列
    refund_amount: int
