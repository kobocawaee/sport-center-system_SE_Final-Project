"""唯一計價入口（AD-7）：純函式，無 I/O、不取時間。

金額為整數（元）；折扣為 Decimal；多時段先加總再四捨五入一次（half-up）。
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Protocol, Sequence
from zoneinfo import ZoneInfo

from app.platform.errors import DomainError

_TAIPEI = ZoneInfo("Asia/Taipei")  # 刻意不 import clock：本模組不得依賴時間來源

WEEKDAY = "weekday"
HOLIDAY = "holiday"


class PriceRuleLike(Protocol):
    venue_id: int
    time_type: str
    effective_date: date
    price: int  # 每小時價格（元）


@dataclass(frozen=True)
class Slot:
    """一個 1 小時的預約時段。"""

    venue_id: int
    start: datetime


def _to_taipei(dt: datetime) -> datetime:
    return dt.replace(tzinfo=_TAIPEI) if dt.tzinfo is None else dt.astimezone(_TAIPEI)


def time_type(slot_start: datetime) -> str:
    """週六、週日為 holiday，其餘 weekday；國定假日不特別處理。"""
    return HOLIDAY if _to_taipei(slot_start).weekday() >= 5 else WEEKDAY


def pick_price_rule(
    rules: Iterable[PriceRuleLike], venue_id: int, time_type: str, use_date: date
) -> PriceRuleLike:
    """取符合場地與時段類型、使用日已生效且生效日最晚的規則；無則 NO_PRICE_RULE。"""
    best = None
    for r in rules:
        if r.venue_id != venue_id or r.time_type != time_type or r.effective_date > use_date:
            continue
        if best is None or r.effective_date > best.effective_date:
            best = r
    if best is None:
        raise DomainError("NO_PRICE_RULE", {"venue_id": venue_id, "time_type": time_type})
    return best


def _check_discount(discount: Decimal) -> None:
    if not isinstance(discount, Decimal):
        raise TypeError("折扣必須是 Decimal")


def _round_half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def simple_amount(price: int, discount: Decimal) -> int:
    """單一價格 × 折扣，四捨五入（half-up）。"""
    _check_discount(discount)
    return _round_half_up(Decimal(price) * discount)


def reservation_amount(
    slots: Sequence[Slot], rules: Iterable[PriceRuleLike], discount: Decimal
) -> int:
    """各時段（每個 1 小時）價格先加總，乘折扣後四捨五入一次。"""
    _check_discount(discount)
    if not slots:
        raise ValueError("至少需要一個時段")
    rules = list(rules)
    total = 0
    for s in slots:
        local = _to_taipei(s.start)
        total += pick_price_rule(rules, s.venue_id, time_type(local), local.date()).price
    return _round_half_up(Decimal(total) * discount)
