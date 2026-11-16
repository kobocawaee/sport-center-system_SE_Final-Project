"""會員票券的付款來源（PayableSource，source_type=member_ticket）。不開交易、不 commit。

`target`：會員自己買是 `ticket_type_id`；員工代買（Story 5.4）是 `CounterTarget`。
付款前沒有來源列，重複購買只靠 Idempotency-Key 擋（付款後才建立票券）。
"""
from dataclasses import dataclass
from datetime import timedelta

from app.domain.pricing import simple_amount
from app.modules.access import repository as repo
from app.modules.identity import public as identity
from app.modules.payments.source import Prepared
from app.platform.clock import taipei_date
from app.platform.errors import DomainError


@dataclass(frozen=True)
class CounterTarget:
    """員工代買的 target：指定會員與票種（會員自己買時 target 只是 ticket_type_id）。"""

    member_id: int
    ticket_type_id: int


def _resolve(payer, target) -> tuple[int, int]:
    """回傳 (member_id, ticket_type_id)；target 型別與付款者不符一律 FORBIDDEN。"""
    if payer.kind == "member" and isinstance(target, int):
        return payer.id, target
    if payer.kind == "staff" and isinstance(target, CounterTarget):
        return target.member_id, target.ticket_type_id
    raise DomainError("FORBIDDEN")


def _lock_and_load(uow, member_id: int, ticket_type_id: int) -> dict:
    """鎖順序 member → ticket_type（與 ReservationSource 一致，避免死結）。

    prepare 與 apply_paid 都經這裡：兩者在 `pay()` 的同一個交易內，從讀價到建票之間票種不會被改價或下架。
    """
    if not identity.lock_member(uow, member_id):
        raise DomainError("NOT_FOUND")
    t = repo.get_ticket_type(uow.session, ticket_type_id, for_update=True)
    if t is None:
        raise DomainError("NOT_FOUND")
    if t["status"] != "active":
        raise DomainError("TICKET_TYPE_UNAVAILABLE")
    return t


def _amount(uow, member_id: int, price: int) -> int:
    category = identity.get_member_category(uow, member_id)
    if category is None:
        raise DomainError("NOT_FOUND")
    rate = identity.get_discount_rate(uow, category, taipei_date(uow.now))
    return simple_amount(price, rate)


class MemberTicketSource:
    def prepare(self, uow, payer, target) -> Prepared:
        member_id, ticket_type_id = _resolve(payer, target)
        t = _lock_and_load(uow, member_id, ticket_type_id)
        return Prepared(member_id=member_id, amount=_amount(uow, member_id, t["price"]), item_name=t["name"])

    def apply_paid(self, uow, payer, target, method: str) -> int:
        member_id, ticket_type_id = _resolve(payer, target)
        t = _lock_and_load(uow, member_id, ticket_type_id)  # kind、venue_id 與次數都從「鎖住的」票種列複製
        start = taipei_date(uow.now)
        if t["kind"] == "monthly":
            total = remaining = None
        elif t["kind"] == "single":
            total = remaining = 1
        else:
            total = remaining = t["uses"]
        return repo.insert_member_ticket(
            uow.session,
            member_id=member_id,
            ticket_type_id=t["id"],
            venue_id=t["venue_id"],
            kind=t["kind"],
            total_uses=total,
            remaining_uses=remaining,
            start_date=start,
            end_date=start + timedelta(days=t["valid_days"] - 1),
            amount_payable=_amount(uow, member_id, t["price"]),
            created_at=uow.now,
        )

    def lock_for_refund(self, uow, source_id: int) -> int:
        """鎖順序 member → member_ticket；不做本人檢查（由 Story 6.3 呼叫端負責）。回傳票券的 member_id。"""
        member_id = repo.get_member_ticket_owner(uow.session, source_id)
        if member_id is None or not identity.lock_member(uow, member_id):
            raise DomainError("NOT_FOUND")
        if repo.lock_member_ticket(uow.session, source_id) is None:
            raise DomainError("NOT_FOUND")
        return member_id

    def refund_preview(self, uow, payer, source_id: int):
        raise NotImplementedError("Story 6.3 實作")

    def apply_refunded(self, uow, source_id: int, amount: int) -> None:
        """把票券改為 `refunded`；已是 `refunded` 時維持原狀、不丟錯。

        「哪些票可退」與退費金額試算屬 Story 6.3，這裡不檢查有效狀態。
        """
        if not repo.mark_refunded(uow.session, source_id):
            raise DomainError("NOT_FOUND")
