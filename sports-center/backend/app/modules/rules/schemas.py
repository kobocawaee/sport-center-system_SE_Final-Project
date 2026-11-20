from typing import Annotated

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
    updated_at: TaipeiDatetime


class RuleParameterIn(BaseModel):
    """`value` 只收 JSON 數字（字串、null、布林、NaN／Infinity 皆為 400）；範圍由 Service 檢查（422）。"""

    model_config = ConfigDict(extra="forbid")
    value: StrictInt | Annotated[StrictFloat, Field(allow_inf_nan=False)]
