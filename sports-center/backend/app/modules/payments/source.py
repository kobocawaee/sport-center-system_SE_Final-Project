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

    def lock_for_refund(self, uow, source_id: int) -> int:
        """退款前鎖來源（鎖順序 member → 來源列 → payment），回傳該來源的 member_id。

        由 `payments.refund` 在加總付款／退款之前呼叫，讓同來源的並行退款排隊（Story 6.1）。
        不做本人檢查（權限由呼叫端負責）；找不到來源拋 `DomainError("NOT_FOUND")`。
        """
        ...

    def apply_refunded(self, uow, source_id: int, amount: int) -> None: ...


_REGISTRY: dict[str, PayableSource] = {}


def register_source(source_type: str, source: PayableSource) -> None:
    _REGISTRY[source_type] = source


def register_source_if_absent(source_type: str, source: PayableSource) -> None:
    """已有註冊（例如測試先放的 FakeSource）就保留，否則註冊。供 `create_app` 啟動時掛上真實來源。"""
    _REGISTRY.setdefault(source_type, source)


def unregister_source(source_type: str) -> None:
    _REGISTRY.pop(source_type, None)


def get_source(source_type: str) -> PayableSource:
    try:
        return _REGISTRY[source_type]
    except KeyError:
        raise DomainError("NOT_FOUND") from None
