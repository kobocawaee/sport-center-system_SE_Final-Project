"""會員票券的付款來源（PayableSource，source_type=member_ticket）。不開交易、不 commit。

`target` 是 `ticket_type_id`：付款前沒有來源列，重複購買只靠 Idempotency-Key 擋（付款後才建立票券）。
"""
from datetime import timedelta

from app.domain.pricing import simple_amount
from app.modules.access import repository as repo
from app.modules.identity import public as identity
from app.modules.payments.source import Prepared
from app.platform.clock import taipei_date
from app.platform.errors import DomainError


def _check_payer(payer) -> None:
    if payer.kind != "member":  # 櫃台代買（員工）由 Story 5.4 擴充
        raise DomainError("FORBIDDEN")


def _active_type(uow, ticket_type_id: int, *, for_update: bool = False) -> dict:
    t = repo.get_ticket_type(uow.session, ticket_type_id, for_update=for_update)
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
    def prepare(self, uow, payer, target: int) -> Prepared:
        _check_payer(payer)
        t = _active_type(uow, target)
        return Prepared(member_id=payer.id, amount=_amount(uow, payer.id, t["price"]), item_name=t["name"])

    def apply_paid(self, uow, payer, target: int, method: str) -> int:
        _check_payer(payer)
        # 鎖順序 member → ticket_type；kind、venue_id 與次數都從「鎖住的」票種列複製
        if not identity.lock_member(uow, payer.id):
            raise DomainError("NOT_FOUND")
        t = _active_type(uow, target, for_update=True)
        start = taipei_date(uow.now)
        if t["kind"] == "monthly":
            total = remaining = None
        elif t["kind"] == "single":
            total = remaining = 1
        else:
            total = remaining = t["uses"]
        return repo.insert_member_ticket(
            uow.session,
            member_id=payer.id,
            ticket_type_id=t["id"],
            venue_id=t["venue_id"],
            kind=t["kind"],
            total_uses=total,
            remaining_uses=remaining,
            start_date=start,
            end_date=start + timedelta(days=t["valid_days"] - 1),
            amount_payable=_amount(uow, payer.id, t["price"]),
            created_at=uow.now,
        )

    def apply_refunded(self, uow, source_id: int, amount: int) -> None:
        raise NotImplementedError("Story 6.1 實作")
