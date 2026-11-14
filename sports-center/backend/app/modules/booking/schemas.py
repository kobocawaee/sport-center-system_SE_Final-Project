"""價格規則與身分別折扣的請求／回應型別（Story 4.3）。自訂訊息不含使用者輸入值。"""
from datetime import date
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
