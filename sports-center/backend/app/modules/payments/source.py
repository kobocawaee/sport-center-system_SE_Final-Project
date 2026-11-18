"""PayableSource 協定與 registry：付款來源（場地預約、會員票券、課程報名）各自實作並註冊。"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol

from app.platform.errors import DomainError

SOURCE_TYPES = ("reservation", "member_ticket", "enrollment")


@dataclass(frozen=True)
class Prepared:
    member_id: int
    amount: int  # 新台幣元
    item_name: str


@dataclass(frozen=True)
class RefundPreview:
    """退款試算結果（唯讀，Story 6.2）。`basis`：`full`（全額）、`after_deadline`（超過期限不退）、`unpaid`（尚未付款）。"""

    member_id: int
    item_name: str
    paid_amount: int
    refundable_amount: int
    basis: str
    refund_deadline: datetime | None
    # 計次卡的計算方式（Story 6.3）；預約與單次票、月票為 None
    remaining_uses: int | None = None
    total_uses: int | None = None
    fee_rate: Decimal | None = None


@dataclass(frozen=True)
class RefundResult:
    """退費結果（Story 6.3）。金額為 0 時不寫退款列，`refund_id` 為 None。"""

    refund_id: int | None
    refund_amount: int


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

    def request_refund(self, uow, payer, source_id: int) -> RefundResult:
        """使用者申請退費（Story 6.3）：本人檢查（會員非本人拋 `NOT_FOUND`，先於任何資格判斷）→ 鎖來源 → 判斷資格 → 算金額 → 退款。
        不開交易、不 commit；呼叫 `refund` 前不得持有 member 以外的鎖。目前只有會員票券實作；預約退款走取消預約。"""
        ...

    def refund_preview(self, uow, payer, source_id: int) -> RefundPreview:
        """唯讀試算可退金額（Story 6.2）：不寫入任何資料、不鎖列；來源不存在拋 `NOT_FOUND`。
        會員身分的 `payer` 試算他人的來源也拋 `NOT_FOUND`，且須先於任何「不可取消／退費」的判斷（不洩漏他人狀態，比照 `prepare`）；
        員工身分不做本人檢查，權限由呼叫端負責。不可取消／退費的來源拋該來源自己的 `DomainError`。"""
        ...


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
