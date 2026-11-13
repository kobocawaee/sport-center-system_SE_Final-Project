"""PayableSource 協定與 registry：付款來源（場地預約、會員票券、課程報名）各自實作並註冊。"""
from dataclasses import dataclass
from typing import Any, Protocol

from app.platform.errors import DomainError

SOURCE_TYPES = ("reservation", "member_ticket", "enrollment")


@dataclass(frozen=True)
class Prepared:
    member_id: int
    amount: int  # 新台幣元
    item_name: str


class PayableSource(Protocol):
    def prepare(self, uow, payer, target: Any) -> Prepared:
        """唯讀：回傳付款會員、金額、項目名稱。"""
        ...

    def apply_paid(self, uow, payer, target: Any, method: str) -> int:
        """把來源標為已付／建立來源紀錄，回傳 source_id。不滿足條件時拋 DomainError。"""
        ...

    def apply_refunded(self, uow, source_id: int, amount: int) -> None: ...


_REGISTRY: dict[str, PayableSource] = {}


def register_source(source_type: str, source: PayableSource) -> None:
    _REGISTRY[source_type] = source


def unregister_source(source_type: str) -> None:
    _REGISTRY.pop(source_type, None)


def get_source(source_type: str) -> PayableSource:
    try:
        return _REGISTRY[source_type]
    except KeyError:
        raise DomainError("NOT_FOUND") from None
