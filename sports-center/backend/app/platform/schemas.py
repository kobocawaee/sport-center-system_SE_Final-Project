"""共用的 API 輸出型別。"""
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, PlainSerializer

_TAIPEI = ZoneInfo("Asia/Taipei")


def _require_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("時間必須帶時區")
    return value.astimezone(_TAIPEI)


# 輸入須為 aware；輸出一律轉台北時區並序列化為 ISO 8601（…+08:00）。純日期直接用 `date`（YYYY-MM-DD）。
TaipeiDatetime = Annotated[
    datetime,
    AfterValidator(_require_aware),
    PlainSerializer(lambda v: v.astimezone(_TAIPEI).isoformat(), return_type=str, when_used="json"),
]
