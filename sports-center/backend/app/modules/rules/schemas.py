from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from app.platform.schemas import TaipeiDatetime


class RuleParameterOut(BaseModel):
    key: str
    value: float
    value_type: str
    description: str
    min: float
    max: float
    integer: bool
    effect: Literal["new_only", "immediate"]  # 生效方式：只影響之後建立的交易／立即生效（既有預約與報名也適用）
    updated_at: TaipeiDatetime


class RuleParameterIn(BaseModel):
    """`value` 只收 JSON 數字（字串、null、布林、NaN／Infinity 皆為 400）；範圍由 Service 檢查（422）。"""

    model_config = ConfigDict(extra="forbid")
    value: StrictInt | Annotated[StrictFloat, Field(allow_inf_nan=False)]
